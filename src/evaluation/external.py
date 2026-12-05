"""External validation (CheXpert helper + generic evaluator) and simple domain-shift statistics."""

import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from torch.utils.data import DataLoader
from tqdm.auto import tqdm

from src.config import DISEASES, Config
from src.data.dataset import CXRDataset, _process
from src.evaluation.evaluate import predict_array_folds, sigmoid, to_logit
from src.evaluation.metrics import per_class_auroc, per_class_ece

CHEXPERT_MAP = {
    "Atelectasis": "Atelectasis",
    "Cardiomegaly": "Cardiomegaly",
    "Consolidation": "Consolidation",
    "Edema": "Edema",
    "Pleural Effusion": "Effusion",
    "Pneumonia": "Pneumonia",
    "Pneumothorax": "Pneumothorax",
}


def load_chexpert_df(csv_path, images_root, n=5000, seed=42):
    """Frontal CheXpert images with NIH-style columns. Uncertain labels (-1) become NaN (ignored
    per class),
    blank labels become 0."""
    df = pd.read_csv(csv_path)
    df = df[df["Frontal/Lateral"] == "Frontal"]
    df = df.sample(n=min(n, len(df)), random_state=seed).reset_index(drop=True)
    root = Path(images_root)

    def resolve(p):
        for cand in (root / p, root / "/".join(p.split("/")[1:]), root.parent / p):
            if cand.exists():
                return str(cand)
        return None

    out = pd.DataFrame(
        {
            "path": df["Path"].map(resolve),
            "sex": df.get("Sex"),
            "age": df.get("Age"),
            "view": df.get("AP/PA"),
        }
    )
    for src, dst in CHEXPERT_MAP.items():
        v = df[src].astype(float)
        out[dst] = v.fillna(0.0).where(v != -1, np.nan)  # blank -> 0, uncertain (-1) -> NaN
    print(f"Resolved {out['path'].notna().sum()} of {len(out)} image paths")
    return out[out["path"].notna()].reset_index(drop=True)


def preprocess_external(df, cfg: Config):
    jobs = [
        (i, p, cfg.img_size, cfg.use_clahe, cfg.clahe_clip, cfg.clahe_tile)
        for i, p in enumerate(df["path"])
    ]
    arr = np.zeros((len(df), cfg.img_size, cfg.img_size), np.uint8)
    ok = np.zeros(len(df), bool)
    with Pool() as pool:
        for i, img, _, _ in tqdm(
            pool.imap(_process, jobs, chunksize=16), total=len(jobs), desc="external preprocess"
        ):
            if img is not None:
                arr[i], ok[i] = img, True
    return arr[ok], df[ok].reset_index(drop=True)


def evaluate_external(cfg: Config, ext_df: pd.DataFrame, gamma: float, name="chexpert"):
    """ext_df needs a `path` column and NIH-named label columns (NaN = ignore). Works for CheXpert
    or PadChest
    once the labels are mapped to NIH class names."""
    res = cfg.work("results")
    final_cfg = json.loads((res / "final_config.json").read_text())
    use_tta, archs = final_cfg["use_tta"], final_cfg["archs"]
    temps = np.array([final_cfg["temperatures"][d] for d in DISEASES])
    arr, ext_df = preprocess_external(ext_df, cfg)
    common = [d for d in DISEASES if d in ext_df.columns]
    labels = np.stack(
        [ext_df[d].values if d in common else np.full(len(ext_df), np.nan) for d in DISEASES], 1
    )
    loader = DataLoader(
        CXRDataset(arr, np.arange(len(arr)), np.nan_to_num(labels)),
        batch_size=cfg.batch_size * 2,
        shuffle=False,
        num_workers=0,
    )
    p = np.mean(
        [predict_array_folds(cfg, a, gamma, loader, use_tta).mean(0) for a in archs], axis=0
    )
    p_cal = sigmoid(to_logit(p) / temps[None, :])

    nih = pd.read_csv(res / "per_class_metrics.csv").set_index("disease")["auroc"]
    rows = []
    for c, d in enumerate(DISEASES):
        if d not in common:
            continue
        valid = ~np.isnan(labels[:, c])
        y = labels[valid, c].astype(int)
        if y.sum() < 5 or (1 - y).sum() < 5:
            continue
        auc = per_class_auroc(y[:, None], p[valid, c][:, None])[0]
        ece_raw = per_class_ece(y[:, None], p[valid, c][:, None])[0][0]
        ece_cal = per_class_ece(y[:, None], p_cal[valid, c][:, None])[0][0]
        rows.append(
            {
                "disease": d,
                "n_valid": int(valid.sum()),
                "n_pos": int(y.sum()),
                "nih_auroc": nih[d],
                f"{name}_auroc": auc,
                "abs_drop": nih[d] - auc,
                "rel_drop_%": 100 * (nih[d] - auc) / nih[d],
                "ece_raw": ece_raw,
                "ece_with_nih_temperature": ece_cal,
            }
        )
    table = pd.DataFrame(rows)
    mean = table.drop(columns="disease").mean(numeric_only=True)
    table.loc[len(table)] = ["MEAN"] + mean.tolist()
    table.to_csv(res / f"external_validation_{name}.csv", index=False)
    print(f"[External Validation] {name}, {len(arr)} images")
    print(table.round(4).to_string(index=False))

    # simple evidence for the domain-shift analysis
    nih_arr = np.load(cfg.cache_path_local, mmap_mode="r")
    test = pd.read_csv(cfg.work("meta") / "meta.csv").query("split == 'test'")
    sample = np.sort(
        np.random.RandomState(0).choice(
            test["idx"].values, size=min(2000, len(test)), replace=False
        )
    )
    nih_imgs = np.asarray(nih_arr[sample], dtype=np.float32)
    stats = pd.DataFrame(
        [
            {
                "dataset": "NIH test",
                "mean_intensity": nih_imgs.mean(),
                "std_intensity": nih_imgs.std(),
                **{f"prev_{d}_%": 100 * test[d].mean() for d in common},
            },
            {
                "dataset": name,
                "mean_intensity": arr.astype(np.float32).mean(),
                "std_intensity": arr.astype(np.float32).std(),
                **{f"prev_{d}_%": 100 * np.nanmean(ext_df[d].values) for d in common},
            },
        ]
    )
    stats.to_csv(res / f"domain_shift_stats_{name}.csv", index=False)
    print(
        "\nDomain-shift evidence (intensity statistics after preprocessing and class prevalence):"
    )
    print(stats.round(3).T.to_string(header=False))
    return table, stats
