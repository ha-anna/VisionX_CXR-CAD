"""Final evaluation on the fixed test set: single vs ensemble, TTA, per-class metrics,
operating points, calibration (temperature scaling), subgroup analysis. Thresholds and
temperatures are fitted on OOF validation predictions only; test set is for reporting."""

import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from scipy.optimize import minimize_scalar
from sklearn.calibration import calibration_curve
from sklearn.linear_model import LogisticRegression

from src.config import DISEASES, Config
from src.evaluation.metrics import (
    binary_ece,
    confusion_metrics,
    per_class_auprc,
    per_class_auroc,
    per_class_ece,
    sens_at_spec,
    spec_at_sens,
    threshold_at_sensitivity,
    threshold_at_specificity,
    youden_threshold,
)
from src.models.architectures import build_model
from src.models.train import get_amp_dtype, make_loader, model_name, predict


def _device():
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def to_md(df, floatfmt=".4f"):
    try:
        return df.to_markdown(index=False, floatfmt=floatfmt)
    except Exception:
        return df.to_string(index=False)


def load_model(cfg, arch, gamma, fold, device):
    m = build_model(arch, pretrained=False)
    m.load_state_dict(
        torch.load(cfg.work("ckpt") / f"{model_name(arch, gamma, fold)}.pth", map_location="cpu")
    )
    return m.to(device).eval()


def predict_array_folds(cfg, arch, gamma, loader, tta, cache_prefix=None):
    """Predictions of every fold model for one loader -> (n_folds, N, 14)."""
    device, amp = _device(), get_amp_dtype()
    out = []
    for f in range(cfg.n_folds):
        cache = None
        if cache_prefix:
            cache = (
                cfg.work("preds")
                / f"{model_name(arch, gamma, f)}_{cache_prefix}_{'tta' if tta else 'plain'}.npy"
            )
            if cache.exists():
                out.append(np.load(cache))
                continue
        model = load_model(cfg, arch, gamma, f, device)
        p = predict(model, loader, device, tta=tta, amp_dtype=amp)
        if cache is not None:
            np.save(cache, p)
        out.append(p)
        del model
        torch.cuda.empty_cache()
    return np.stack(out)


def load_oof(cfg, meta, arch, gamma, tta):
    train = meta[meta["split"] == "train"].reset_index(drop=True)
    oof = np.full((len(train), len(DISEASES)), np.nan, dtype=np.float32)
    for f in range(cfg.n_folds):
        p = np.load(
            cfg.work("preds") / f"{model_name(arch, gamma, f)}_val_{'tta' if tta else 'plain'}.npy"
        )
        oof[(train["fold"] == f).values] = p
    assert not np.isnan(oof).any()
    return oof


def to_logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


def fit_temperature(logit, y):
    def nll(log_t):
        z = logit / np.exp(log_t)
        return float(np.mean(np.logaddexp(0, z) - y * z))

    return float(np.exp(minimize_scalar(nll, bounds=(-3, 3), method="bounded").x))


def plot_reliability(y, curves, path, title):
    """curves: {label: probs}. One panel per disease plus a pooled panel."""
    fig, axes = plt.subplots(4, 4, figsize=(16, 16))
    axes = axes.ravel()
    for c in range(len(DISEASES) + 1):
        ax = axes[c]
        yy = y.ravel() if c == len(DISEASES) else y[:, c]
        hi = 0.05
        for label, p in curves.items():
            pp = p.ravel() if c == len(DISEASES) else p[:, c]
            try:
                frac, mean_pred = calibration_curve(yy, pp, n_bins=10, strategy="quantile")
            except ValueError:
                continue
            ax.plot(mean_pred, frac, marker="o", ms=3, label=label)
            hi = max(hi, mean_pred.max(), frac.max())
        ax.plot([0, hi * 1.05], [0, hi * 1.05], "k--", lw=0.8)
        ax.set_title("ALL classes pooled" if c == len(DISEASES) else DISEASES[c], fontsize=9)
        ax.set_xlabel("mean predicted prob", fontsize=7)
        ax.set_ylabel("fraction of positives", fontsize=7)
        if c == 0:
            ax.legend(fontsize=7)
    axes[-1].axis("off")
    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path)
    plt.show()


def run_full_evaluation(cfg: Config, meta: pd.DataFrame, gamma: float, archs=None):
    archs = list(archs or cfg.archs)
    res = cfg.work("results")
    test = meta[meta["split"] == "test"].reset_index(drop=True)
    train = meta[meta["split"] == "train"].reset_index(drop=True)
    y_test = test[DISEASES].values.astype(int)
    y_oof = train[DISEASES].values.astype(int)
    test_loader = make_loader(cfg, test, shuffle=False, batch_size=cfg.batch_size * 2)

    # ---------------------------------------------------------------- predictions
    P_test, P_oof = {}, {}
    for arch in archs:
        for tta in (False, True):
            P_test[(arch, tta)] = predict_array_folds(
                cfg, arch, gamma, test_loader, tta, cache_prefix="test"
            )
            P_oof[(arch, tta)] = load_oof(cfg, meta, arch, gamma, tta)

    def mean_metrics(p, y=y_test):
        return float(np.nanmean(per_class_auroc(y, p))), float(np.nanmean(per_class_auprc(y, p)))

    # ---------------------------------------------------------------- single vs ensemble, TTA
    rows = []
    for arch in archs:
        for tta in (False, True):
            per_fold = np.array([mean_metrics(P_test[(arch, tta)][f]) for f in range(cfg.n_folds)])
            rows.append(
                {
                    "model": f"{arch} (single fold model)",
                    "tta": tta,
                    "mean_auroc": per_fold[:, 0].mean(),
                    "auroc_std": per_fold[:, 0].std(ddof=1),
                    "mean_auprc": per_fold[:, 1].mean(),
                    "auprc_std": per_fold[:, 1].std(ddof=1),
                }
            )
            a, b = mean_metrics(P_test[(arch, tta)].mean(0))
            rows.append(
                {"model": f"{arch} (5-fold average)", "tta": tta, "mean_auroc": a, "mean_auprc": b}
            )
    ens_test = {t: np.mean([P_test[(a, t)].mean(0) for a in archs], axis=0) for t in (False, True)}
    ens_oof = {t: np.mean([P_oof[(a, t)] for a in archs], axis=0) for t in (False, True)}
    for tta in (False, True):
        a, b = mean_metrics(ens_test[tta])
        rows.append(
            {
                "model": "Ensemble (soft voting: " + " + ".join(archs) + ")",
                "tta": tta,
                "mean_auroc": a,
                "mean_auprc": b,
            }
        )
    model_table = pd.DataFrame(rows)
    model_table.to_csv(res / "model_comparison.csv", index=False)
    print(model_table.round(4).to_string(index=False))

    oof_plain = float(np.nanmean(per_class_auroc(y_oof, ens_oof[False])))
    oof_tta = float(np.nanmean(per_class_auroc(y_oof, ens_oof[True])))
    use_tta = oof_tta > oof_plain  # decided on OOF predictions, not on the test set
    print(f"\nOOF ensemble AUROC plain {oof_plain:.4f} vs TTA {oof_tta:.4f} -> use_tta={use_tta}")
    p_test, p_oof = ens_test[use_tta], ens_oof[use_tta]

    # ---------------------------------------------------------------- per-class metrics
    auroc, auprc = per_class_auroc(y_test, p_test), per_class_auprc(y_test, p_test)
    per_class = pd.DataFrame(
        {
            "disease": DISEASES,
            "n_pos_test": y_test.sum(0),
            "prevalence_%": 100 * y_test.mean(0),
            "auroc": auroc,
            "auprc": auprc,
            "spec@sens90": [
                spec_at_sens(y_test[:, c], p_test[:, c], 0.9) for c in range(len(DISEASES))
            ],
            "sens@spec90": [
                sens_at_spec(y_test[:, c], p_test[:, c], 0.9) for c in range(len(DISEASES))
            ],
        }
    )
    per_class.loc[len(per_class)] = [
        "MEAN",
        np.nan,
        np.nan,
        np.nanmean(auroc),
        np.nanmean(auprc),
        per_class["spec@sens90"].mean(),
        per_class["sens@spec90"].mean(),
    ]
    per_class.to_csv(res / "per_class_metrics.csv", index=False)
    print(per_class.round(4).to_string(index=False))
    print(
        f"\nMean AUROC {np.nanmean(auroc):.4f} (target >= 0.80): "
        f"{'PASS' if np.nanmean(auroc) >= 0.80 else 'FAIL'}"
        "   [based on NIH labels, not clinical performance]"
    )

    # ---------------------------------------------------------------- operating points (fit on OOF)
    op_rows, thr_raw = [], {}
    for c, d in enumerate(DISEASES):
        thr = {
            "Youden J": youden_threshold(y_oof[:, c], p_oof[:, c]),
            "Sens 90%": threshold_at_sensitivity(y_oof[:, c], p_oof[:, c], 0.9),
            "Spec 90%": threshold_at_specificity(y_oof[:, c], p_oof[:, c], 0.9),
        }
        thr_raw[d] = thr
        for k, t in thr.items():
            op_rows.append(
                {
                    "disease": d,
                    "criterion": k,
                    "threshold": t,
                    **confusion_metrics(y_test[:, c], p_test[:, c], t),
                }
            )
    op = pd.DataFrame(op_rows)
    op.to_csv(res / "operating_points.csv", index=False)
    op_mean = (
        op.groupby("criterion")[["threshold", "sensitivity", "specificity", "ppv", "npv"]]
        .mean()
        .reset_index()
    )
    op_mean.to_csv(res / "operating_points_mean.csv", index=False)
    print("\nOperating points (thresholds from OOF, metrics on test), mean over diseases:")
    print(op_mean.round(4).to_string(index=False))

    # ---------------------------------------------------------------- calibration
    logit_oof, logit_test = to_logit(p_oof), to_logit(p_test)
    temps = np.array([fit_temperature(logit_oof[:, c], y_oof[:, c]) for c in range(len(DISEASES))])
    global_t = fit_temperature(logit_oof.ravel(), y_oof.ravel())
    p_cal = sigmoid(logit_test / temps[None, :])
    p_glob = sigmoid(logit_test / global_t)
    p_platt = np.zeros_like(p_test)
    for c in range(len(DISEASES)):
        lr = LogisticRegression(C=1e6, max_iter=1000).fit(logit_oof[:, [c]], y_oof[:, c])
        p_platt[:, c] = lr.predict_proba(logit_test[:, [c]])[:, 1]
    cal_rows = []
    for label, p in [
        ("Before scaling", p_test),
        ("Temperature (per-class)", p_cal),
        ("Temperature (global)", p_glob),
        ("Platt a*z+b (backup)", p_platt),
    ]:
        e, m = per_class_ece(y_test, p)
        cal_rows.append(
            {
                "method": label,
                "mean_ece": e.mean(),
                "mean_mce": m.mean(),
                "pooled_ece": binary_ece(y_test.ravel(), p.ravel())[0],
            }
        )
    cal = pd.DataFrame(cal_rows)
    cal.to_csv(res / "calibration_summary.csv", index=False)
    e_before, _ = per_class_ece(y_test, p_test)
    e_after, _ = per_class_ece(y_test, p_cal)
    pd.DataFrame(
        {
            "disease": DISEASES,
            "ece_before": e_before,
            "ece_after_temp": e_after,
            "temperature": temps,
        }
    ).to_csv(res / "calibration_per_class.csv", index=False)
    print("\nCalibration (test set):")
    print(cal.round(4).to_string(index=False))
    print(f"Per-class T: {dict(zip(DISEASES, temps.round(2)))} | global T = {global_t:.2f}")
    after = cal.loc[1, "mean_ece"]
    print(
        f"Mean ECE after temp. scaling = {after:.4f} (target <= 0.10): "
        f"{'PASS' if after <= 0.10 else 'FAIL'}"
    )
    if after > 0.10:
        print(
            "Hint: ECE still high. Try cfg.pos_weight_mode='sqrt' (or lower pos_weight_max) "
            "and retrain, "
            "or use the Platt column as the calibrator."
        )
    plot_reliability(
        y_test,
        {"before": p_test, "temp. scaling": p_cal},
        res / "reliability_diagram.png",
        "Reliability diagram (test set, quantile bins)",
    )

    # ---------------------------------------------------------------- subgroup analysis
    age = test["age"].values
    groups = {
        "sex": [("M", (test["sex"] == "M").values), ("F", (test["sex"] == "F").values)],
        "age": [
            ("0-39", age < 40),
            ("40-59", (age >= 40) & (age < 60)),
            ("60+", (age >= 60) & (age <= 100)),
        ],
        "view": [("PA", (test["view"] == "PA").values), ("AP", (test["view"] == "AP").values)],
    }
    sub_rows, class_tables = [], {}
    for factor, items in groups.items():
        ref_label = max(items, key=lambda it: it[1].sum())[0]
        per = {}
        for label, mask in items:
            per[label] = per_class_auroc(y_test[mask], p_test[mask], min_pos=10)
            sub_rows.append(
                {
                    "factor": factor,
                    "group": label,
                    "n_images": int(mask.sum()),
                    "mean_auroc": np.nanmean(per[label]),
                    "n_classes_used": int(np.isfinite(per[label]).sum()),
                    "mean_prevalence_%": 100 * y_test[mask].mean(),
                    "reference": label == ref_label,
                }
            )
        class_tables[factor] = pd.DataFrame({"disease": DISEASES, **{k: v for k, v in per.items()}})
        class_tables[factor].to_csv(res / f"subgroup_per_class_{factor}.csv", index=False)
    sub = pd.DataFrame(sub_rows)
    sub["gap_vs_reference"] = np.nan
    for factor in groups:
        ref = sub[(sub["factor"] == factor) & sub["reference"]]["mean_auroc"].values[0]
        idx = sub["factor"] == factor
        sub.loc[idx, "gap_vs_reference"] = sub.loc[idx, "mean_auroc"] - ref
    sub["needs_cause_analysis(|gap|>=0.10)"] = sub["gap_vs_reference"].abs() >= 0.10
    sub.to_csv(res / "subgroup_summary.csv", index=False)
    print("\nSubgroup analysis (test set):")
    print(sub.round(4).to_string(index=False))

    # ---------------------------------------------------------------- persist for downstream steps
    thr_cal = {
        d: {k: float(sigmoid(to_logit(np.array([v]))[0] / temps[i])) for k, v in thr_raw[d].items()}
        for i, d in enumerate(DISEASES)
    }
    final_cfg = {
        "gamma": float(gamma),
        "archs": archs,
        "use_tta": bool(use_tta),
        "temperatures": dict(zip(DISEASES, temps.tolist())),
        "global_temperature": global_t,
        "thresholds_raw": thr_raw,
        "thresholds_calibrated": thr_cal,
    }
    (res / "final_config.json").write_text(json.dumps(final_cfg, indent=2))
    np.savez_compressed(
        res / "final_predictions.npz",
        p_test_raw=p_test,
        p_test_cal=p_cal,
        y_test=y_test,
        p_oof_raw=p_oof,
        y_oof=y_oof,
        test_idx=test["idx"].values,
    )

    md = [
        "# Results (based on NIH labels; not clinical performance)\n",
        "## Model comparison and TTA\n",
        to_md(model_table),
        "\n## Per-class metrics (test)\n",
        to_md(per_class),
        "\n## Operating points, mean over diseases\n",
        to_md(op_mean),
        "\n## Calibration\n",
        to_md(cal),
        "\n## Subgroups\n",
        to_md(sub),
    ]
    (res / "results.md").write_text("\n".join(md))
    return {
        "p_test_raw": p_test,
        "p_test_cal": p_cal,
        "y_test": y_test,
        "thr_cal": thr_cal,
        "thr_raw": thr_raw,
        "temps": temps,
        "use_tta": use_tta,
        "test": test,
        "final_cfg": final_cfg,
    }
