"""Grad-CAM, FP/FN case selection and analysis of heatmaps that fall outside the lung regions.

The analyses use the same heatmap as the deployed API: Grad-CAM at the last convolution of every
DenseNet-121 fold model, each scaled to 0-1, then averaged (`src.models.inference.averaged_cam`).
"""

import json
from pathlib import Path

import cv2
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F

from src.config import DISEASES, Config
from src.evaluation.evaluate import _device, load_model
from src.models.architectures import get_target_layer, to_model_input
from src.models.inference import averaged_cam


class GradCAM:
    """Grad-CAM on the last convolutional feature map. Always run in fp32 and eval mode."""

    def __init__(self, model, target_layer):
        self.model = model.eval()
        self.act = None
        target_layer.register_forward_hook(lambda m, i, o: setattr(self, "act", o))

    def __call__(self, x, class_idx):
        """x: (1,3,H,W) normalised tensor. Returns (cam in [0,1] at input size, probs (14,))."""
        self.model.zero_grad(set_to_none=True)
        with torch.enable_grad():
            logits = self.model(x)
            grads = torch.autograd.grad(logits[0, class_idx], self.act)[0]
            weights = grads.mean(dim=(2, 3), keepdim=True)
            cam = F.relu((weights * self.act).sum(1, keepdim=True))
            cam = F.interpolate(cam, size=x.shape[-2:], mode="bilinear", align_corners=False)[0, 0]
        cam = cam - cam.min()
        cam = cam / (cam.max() + 1e-8)
        return cam.detach().cpu().numpy(), torch.sigmoid(logits)[0].detach().cpu().numpy()


def overlay(gray_uint8, cam, alpha=0.4):
    heat = cv2.applyColorMap(np.uint8(255 * cam), cv2.COLORMAP_JET)[:, :, ::-1]
    base = np.repeat(gray_uint8[:, :, None], 3, axis=2)
    return np.uint8((1 - alpha) * base + alpha * heat)


def load_cam_model(cfg: Config, gamma: float, arch="densenet121", fold=None):
    """One fold model wrapped in GradCAM (used by the earlier single-fold analysis)."""
    device = _device()
    model = load_model(cfg, arch, gamma, cfg.cam_fold if fold is None else fold, device)
    return GradCAM(model, get_target_layer(model, arch)), device


def load_cam_models(cfg: Config, gamma: float, arch="densenet121"):
    """Every fold model of one architecture, as the API loads them for Grad-CAM."""
    device = _device()
    return [load_model(cfg, arch, gamma, f, device) for f in range(cfg.n_folds)], device


def ensemble_cam(models, x, class_idx):
    """The API's heatmap: averaged fold Grad-CAM, upsampled to the input size and scaled to 0-1.

    x: (1,3,H,W) normalised tensor. Flip TTA is off, as in the API (`GRADCAM_USE_TTA`).
    """
    cam = averaged_cam(models, x, class_idx, use_tta=False).astype(np.float32)
    height, width = x.shape[-2:]
    cam = cv2.resize(cam, (int(width), int(height)), interpolation=cv2.INTER_LINEAR)
    cam = np.clip(cam, 0.0, None)
    peak = float(cam.max())
    return cam / peak if peak > 1e-12 else np.zeros_like(cam)


def load_saved_evaluation(cfg: Config, meta: pd.DataFrame) -> dict:
    """Rebuild what `run_full_evaluation` returns from its saved files, without predicting again."""
    res = cfg.work("results")
    saved = np.load(res / "final_predictions.npz")
    final_cfg = json.loads((res / "final_config.json").read_text())
    test = meta[meta["split"] == "test"].reset_index(drop=True)
    if not np.array_equal(test["idx"].values, saved["test_idx"]):
        raise ValueError("meta.csv and final_predictions.npz list different test images")
    return {
        "p_test_cal": saved["p_test_cal"],
        "y_test": saved["y_test"],
        "thr_cal": final_cfg["thresholds_calibrated"],
        "test": test,
        "final_cfg": final_cfg,
    }


def _image_tensor(arr, idx, device):
    gray = np.asarray(arr[idx])
    x = torch.from_numpy(gray).float().div(255).view(1, 1, *gray.shape).to(device)
    return gray, to_model_input(x)


def select_error_cases(test, y, p, thr, kind, n, max_per_class=2):
    """Most confident errors first (FP: highest p above threshold; FN: lowest p below threshold)."""
    cands = []
    for c, d in enumerate(DISEASES):
        t = thr[d]["Youden J"]
        if kind == "fp":
            mask, margin = (y[:, c] == 0) & (p[:, c] >= t), p[:, c] - t
        else:
            mask, margin = (y[:, c] == 1) & (p[:, c] < t), t - p[:, c]
        for i in np.where(mask)[0]:
            cands.append((margin[i], i, c))
    cands.sort(reverse=True)
    chosen, used_img, per_class = [], set(), {}
    for _, i, c in cands:
        if i in used_img or per_class.get(c, 0) >= max_per_class:
            continue
        chosen.append((i, c))
        used_img.add(i)
        per_class[c] = per_class.get(c, 0) + 1
        if len(chosen) == n:
            break
    return chosen


def error_case_analysis(cfg: Config, final: dict, gamma: float, out_dir=None):
    """Grad-CAM figures for FP and FN cases. Probabilities are the calibrated ensemble
    probabilities; the heatmap is the API's average over the DenseNet-121 fold models."""
    reports = Path(out_dir) if out_dir is not None else cfg.work("reports")
    reports.mkdir(parents=True, exist_ok=True)
    models, device = load_cam_models(cfg, gamma)
    arr = np.load(cfg.cache_path_local, mmap_mode="r")
    test, y, p, thr = final["test"], final["y_test"], final["p_test_cal"], final["thr_cal"]
    out = {}
    for kind in ("fp", "fn"):
        cases = select_error_cases(test, y, p, thr, kind, cfg.n_error_cases)
        fig, axes = plt.subplots(2, len(cases), figsize=(3.2 * len(cases), 6.6))
        rows = []
        for k, (i, c) in enumerate(cases):
            gray, x = _image_tensor(arr, test["idx"].iloc[i], device)
            heat = ensemble_cam(models, x, c)
            axes[0, k].imshow(gray, cmap="gray")
            axes[1, k].imshow(overlay(gray, heat))
            axes[0, k].set_title(
                f"{kind.upper()}-{k + 1} {DISEASES[c]}\n{test['image'].iloc[i]}", fontsize=7
            )
            axes[1, k].set_title(
                f"p={p[i, c]:.2f} thr={thr[DISEASES[c]]['Youden J']:.2f} GT={int(y[i, c])}",
                fontsize=7,
            )
            axes[0, k].axis("off")
            axes[1, k].axis("off")
            rows.append(
                {
                    "case": f"{kind.upper()}-{k + 1}",
                    "image": test["image"].iloc[i],
                    "disease": DISEASES[c],
                    "prob_calibrated": float(p[i, c]),
                    "ground_truth": int(y[i, c]),
                    "true_labels": test["labels"].iloc[i],
                    "view": test["view"].iloc[i],
                    "gradcam_analysis": "",
                    "cause (model error vs label error)": "",
                }
            )
        fig.suptitle(
            f"Top {kind.upper()} cases (Grad-CAM of the "
            f"{'predicted' if kind == 'fp' else 'missed'} class)"
        )
        fig.tight_layout()
        fig.savefig(reports / f"error_cases_{kind}.png", dpi=130)
        plt.show()
        out[kind] = pd.DataFrame(rows)
        out[kind].to_csv(reports / f"error_cases_{kind}.csv", index=False)
        print(
            out[kind][
                ["case", "image", "disease", "prob_calibrated", "ground_truth", "true_labels"]
            ]
            .round(3)
            .to_string(index=False)
        )
    return out


def load_lung_segmenter(device):
    """Optional lung segmentation (torchxrayvision PSPNet). Returns a function gray224 -> bool mask
    or None."""
    try:
        import torchxrayvision as xrv  # type: ignore[import-not-found]

        seg = xrv.baseline_models.chestx_det.PSPNet().to(device).eval()
        li, ri = seg.targets.index("Left Lung"), seg.targets.index("Right Lung")
    except Exception as e:  # noqa: BLE001
        print(f"Lung segmentation unavailable ({e}); falling back to manual review only")
        return None

    @torch.no_grad()
    def region(gray224):
        img = cv2.resize(gray224, (512, 512)).astype(np.float32)
        img = (img / 255.0) * 2048.0 - 1024.0  # xrv convention: [-1024, 1024]
        out = torch.sigmoid(seg(torch.from_numpy(img)[None, None].to(device)))[0]
        m = ((out[li] > 0.5) | (out[ri] > 0.5)).cpu().numpy().astype(np.uint8)
        m = cv2.resize(m, gray224.shape[::-1], interpolation=cv2.INTER_NEAREST)
        pts = cv2.findNonZero(m)
        if pts is None:
            return np.zeros_like(m, dtype=bool)
        hull = cv2.convexHull(pts)  # hull also covers the mediastinum/heart
        filled = np.zeros_like(m)
        cv2.fillConvexPoly(filled, hull, 1)
        return filled.astype(bool)

    return region


CATEGORIES = "bone/device/text/background/abdomen/chest wall/anatomy/none"


def select_outside_lung_sample(p, thr_vec, n_sample, seed, pick="score"):
    """Images flagged for at least one finding, and the finding to explain for each.

    pick="score": the flagged finding with the highest calibrated score, as the viewer shows it.
    pick="ratio": the finding furthest above its cutoff in relative terms (score / cutoff), the
    original rule. It favours findings with tiny cutoffs, such as Hernia, even at scores near 0.
    Returns a list of (row, finding index).
    """
    p = np.asarray(p, dtype=float)
    thr_vec = np.asarray(thr_vec, dtype=float)
    flagged = p >= thr_vec
    positive = np.where(flagged.any(1))[0]
    rng = np.random.RandomState(seed)
    sample = rng.choice(positive, size=min(n_sample, len(positive)), replace=False)
    out = []
    for i in sample:
        if pick == "score":
            c = int(np.argmax(np.where(flagged[i], p[i], -np.inf)))
        elif pick == "ratio":
            c = int(np.argmax(p[i] / thr_vec))
        else:
            raise ValueError(f"unknown pick: {pick}")
        out.append((int(i), c))
    return out


def outside_lung_analysis(
    cfg: Config, final: dict, gamma: float, n_sample=100, n_show=8, out_dir=None, pick="score"
):
    """Grad-CAM of one flagged finding on flagged test images; share of strong activation that
    falls outside the (hull of the) lung region. Categories are filled in by hand: bone, device,
    text/marker, background, abdomen (below the diaphragm, for a lung finding), chest wall,
    anatomy (where the finding itself lies outside the mask, such as the pleura) or none."""
    reports = Path(out_dir) if out_dir is not None else cfg.work("reports")
    reports.mkdir(parents=True, exist_ok=True)
    models, device = load_cam_models(cfg, gamma)
    region_fn = load_lung_segmenter(device)
    arr = np.load(cfg.cache_path_local, mmap_mode="r")
    test, p, thr = final["test"], final["p_test_cal"], final["thr_cal"]
    thr_vec = np.array([thr[d]["Youden J"] for d in DISEASES])
    rows, cache = [], {}
    for i, c in select_outside_lung_sample(p, thr_vec, n_sample, cfg.seed, pick):
        gray, x = _image_tensor(arr, test["idx"].iloc[i], device)
        heat = ensemble_cam(models, x, c)
        strong = heat >= 0.5
        outside = np.nan
        if region_fn is not None:
            lung = region_fn(gray)
            outside = float((strong & ~lung).sum() / max(strong.sum(), 1))
        rows.append(
            {
                "image": test["image"].iloc[i],
                "disease": DISEASES[c],
                "prob": float(p[i, c]),
                "cutoff": float(thr_vec[c]),
                "outside_fraction": outside,
                f"manual_category({CATEGORIES})": "",
            }
        )
        cache[test["image"].iloc[i]] = (gray, heat)
    df = pd.DataFrame(rows)
    if region_fn is not None:
        df["activation_outside_lungs"] = df["outside_fraction"] > 0.5
        n_out = int(df["activation_outside_lungs"].sum())
        print(
            f"Analysed {len(df)} cases: inside lungs {len(df) - n_out} "
            f"({100 * (len(df) - n_out) / len(df):.0f}%), "
            f"outside lungs {n_out} ({100 * n_out / len(df):.0f}%)"
        )
        show = df[df["activation_outside_lungs"]].sort_values("outside_fraction", ascending=False)
        if len(show) < n_show:
            show = df.sort_values("outside_fraction", ascending=False).head(n_show)
    else:
        show = df.head(n_show)
    df.to_csv(reports / "outside_lung_analysis.csv", index=False)
    n_cols = 4
    n_rows = max(1, int(np.ceil(len(show) / n_cols)))
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(14, 3.75 * n_rows), squeeze=False)
    for ax in axes.ravel():
        ax.axis("off")
    for ax, r in zip(axes.ravel(), show.itertuples()):
        gray, heat = cache[r.image]
        ax.imshow(overlay(gray, heat))
        ax.set_title(
            f"{r.image}\n{r.disease} p={r.prob:.2f} out={r.outside_fraction:.2f}", fontsize=7
        )
    fig.suptitle(f"Activation outside the lungs (Grad-CAM averaged over {len(models)} folds)")
    fig.tight_layout()
    fig.savefig(reports / "outside_lung_cases.png", dpi=130)
    plt.show()
    return df
