"""Training: GPU augmentation, per-fold early stopping, gamma experiment, CV runner."""

import json
import math
import random
import time

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from torch.optim import AdamW
from torch.optim.lr_scheduler import CosineAnnealingLR
from torch.utils.data import DataLoader
from tqdm.auto import tqdm

from src.config import DISEASES, Config
from src.data.dataset import CXRDataset
from src.evaluation.metrics import per_class_auprc, per_class_auroc, per_class_ece
from src.models.architectures import build_model, to_model_input
from src.models.losses import FocalLoss, compute_pos_weight


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


def get_amp_dtype():
    if not torch.cuda.is_available():
        return None
    return torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16


def model_name(arch, gamma, fold):
    return f"{arch}_g{float(gamma):g}_f{fold}"


def gpu_augment(x, cfg: Config):
    """x: (B,1,H,W) float in [0,1]. Random affine (+optional horizontal flip) and
    contrast/brightness."""
    B, dev = x.size(0), x.device

    def rnd():
        return torch.rand(B, device=dev) * 2 - 1

    ang = rnd() * math.radians(cfg.aug_rotate)
    sc = 1.0 + rnd() * cfg.aug_scale
    tx, ty = rnd() * cfg.aug_translate * 2, rnd() * cfg.aug_translate * 2
    flip = torch.ones(B, device=dev)
    if cfg.aug_hflip:
        r = torch.rand(B, device=dev)
        flip = torch.where(r < 0.5, -torch.ones_like(r), torch.ones_like(r))
    cos, sin = torch.cos(ang) / sc, torch.sin(ang) / sc
    theta = torch.zeros(B, 2, 3, device=dev)
    theta[:, 0, 0], theta[:, 0, 1], theta[:, 0, 2] = cos * flip, -sin, tx
    theta[:, 1, 0], theta[:, 1, 1], theta[:, 1, 2] = sin * flip, cos, ty
    grid = F.affine_grid(theta, list(x.shape), align_corners=False)
    x = F.grid_sample(x, grid, mode="bilinear", padding_mode="border", align_corners=False)
    c = (1.0 + rnd() * cfg.aug_contrast).view(B, 1, 1, 1)
    b = (rnd() * 0.1).view(B, 1, 1, 1)
    return ((x - 0.5) * c + 0.5 + b).clamp(0, 1)


def make_loader(cfg, df, shuffle, drop_last=False, batch_size=None):
    ds = CXRDataset(cfg.cache_path_local, df["idx"].values, df[DISEASES].values)
    kw = dict(num_workers=cfg.num_workers, pin_memory=torch.cuda.is_available())
    if cfg.num_workers > 0:
        kw.update(persistent_workers=True, prefetch_factor=4)
    return DataLoader(
        ds, batch_size=batch_size or cfg.batch_size, shuffle=shuffle, drop_last=drop_last, **kw
    )


@torch.no_grad()
def predict(model, loader, device, tta=False, amp_dtype=None):
    """Sigmoid probabilities (N, 14). tta=True averages the image and its horizontal flip."""
    model.eval()
    outs = []
    for xb, _ in loader:
        x = to_model_input(xb.to(device, non_blocking=True).float().div_(255).unsqueeze(1))
        x = x.contiguous(memory_format=torch.channels_last)
        with torch.autocast(
            device_type=device.type, dtype=amp_dtype, enabled=amp_dtype is not None
        ):
            p = torch.sigmoid(model(x).float())
            if tta:
                p = 0.5 * (p + torch.sigmoid(model(x.flip(-1)).float()))
        outs.append(p.cpu())
    return torch.cat(outs).numpy()


def train_fold(cfg: Config, meta: pd.DataFrame, arch: str, fold: int, gamma: float):
    name = model_name(arch, gamma, fold)
    summary_path = cfg.work("logs") / f"{name}_summary.json"
    if summary_path.exists():
        print(f"[skip] {name} already trained")
        return json.loads(summary_path.read_text())

    set_seed(cfg.seed + fold)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    amp_dtype = get_amp_dtype()
    train_df = meta[(meta["split"] == "train") & (meta["fold"] != fold)]
    val_df = meta[(meta["split"] == "train") & (meta["fold"] == fold)]
    train_loader = make_loader(cfg, train_df, shuffle=True, drop_last=True)
    val_loader = make_loader(cfg, val_df, shuffle=False, batch_size=cfg.batch_size * 2)
    y_val = val_df[DISEASES].values.astype(int)

    pos_weight = compute_pos_weight(
        train_df[DISEASES].values, cfg.pos_weight_mode, cfg.pos_weight_max
    ).to(device)
    model = build_model(arch).to(device).to(memory_format=torch.channels_last)  # type: ignore[call-overload]
    criterion = FocalLoss(gamma, pos_weight).to(device)
    optimizer = AdamW(model.parameters(), lr=cfg.lr[arch], weight_decay=cfg.weight_decay)
    scheduler = CosineAnnealingLR(optimizer, T_max=cfg.epochs)
    scaler = torch.amp.GradScaler(  # type: ignore[attr-defined]
        "cuda", enabled=(amp_dtype == torch.float16)
    )

    ckpt_path = cfg.work("ckpt") / f"{name}.pth"
    best, best_epoch, bad, history = -1.0, 0, 0, []
    t0 = time.time()
    print(f"=== {name}: train {len(train_df):,} imgs / val {len(val_df):,} imgs ===")
    for epoch in range(1, cfg.epochs + 1):
        model.train()
        run_loss, n_batches = 0.0, 0
        for xb, yb in tqdm(train_loader, desc=f"epoch {epoch}", leave=False):
            x = gpu_augment(xb.to(device, non_blocking=True).float().div_(255).unsqueeze(1), cfg)
            x = to_model_input(x).contiguous(memory_format=torch.channels_last)
            y = yb.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(
                device_type=device.type, dtype=amp_dtype, enabled=amp_dtype is not None
            ):
                logits = model(x)
            loss = criterion(logits, y)
            scaler.scale(loss).backward()
            scaler.step(optimizer)
            scaler.update()
            run_loss += loss.item()
            n_batches += 1
        scheduler.step()
        val_p = predict(model, val_loader, device, amp_dtype=amp_dtype)
        val_auroc = float(np.nanmean(per_class_auroc(y_val, val_p)))
        val_auprc = float(np.nanmean(per_class_auprc(y_val, val_p)))
        history.append(
            {
                "epoch": epoch,
                "train_loss": run_loss / max(n_batches, 1),
                "val_auroc": val_auroc,
                "val_auprc": val_auprc,
                "lr": optimizer.param_groups[0]["lr"],
                "elapsed_min": (time.time() - t0) / 60,
            }
        )
        print(
            f"epoch {epoch:02d} loss {history[-1]['train_loss']:.4f} val AUROC {val_auroc:.4f} "
            f"AUPRC {val_auprc:.4f}"
        )
        if val_auroc > best + 1e-5:
            best, best_epoch, bad = val_auroc, epoch, 0
            torch.save(model.state_dict(), ckpt_path)
        else:
            bad += 1
            if bad >= cfg.patience:
                print(f"early stopping at epoch {epoch} (best epoch {best_epoch})")
                break

    pd.DataFrame(history).to_csv(cfg.work("logs") / f"{name}_history.csv", index=False)
    model.load_state_dict(torch.load(ckpt_path, map_location=device))
    preds_dir = cfg.work("preds")
    summary = {
        "name": name,
        "arch": arch,
        "fold": fold,
        "gamma": float(gamma),
        "best_epoch": best_epoch,
        "train_minutes": (time.time() - t0) / 60,
        "pos_weight": pos_weight.cpu().tolist(),
    }
    for tta in (False, True):
        p = predict(model, val_loader, device, tta=tta, amp_dtype=amp_dtype)
        tag = "tta" if tta else "plain"
        np.save(preds_dir / f"{name}_val_{tag}.npy", p)
        auroc, auprc = per_class_auroc(y_val, p), per_class_auprc(y_val, p)
        summary[f"val_auroc_{tag}"] = float(np.nanmean(auroc))
        summary[f"val_auprc_{tag}"] = float(np.nanmean(auprc))
        if not tta:
            summary["val_ece"] = float(per_class_ece(y_val, p)[0].mean())
            summary["val_auroc_per_class"] = dict(zip(DISEASES, auroc.tolist()))
    summary_path.write_text(json.dumps(summary, indent=2))
    del model, optimizer
    torch.cuda.empty_cache()
    return summary


def run_cv(cfg: Config, meta: pd.DataFrame, arch: str, gamma: float, folds=None):
    """Train all folds for one architecture and report mean +- std of validation metrics."""
    folds = list(range(cfg.n_folds)) if folds is None else folds
    rows = [train_fold(cfg, meta, arch, f, gamma) for f in folds]
    df = pd.DataFrame(
        [
            {
                "fold": r["fold"],
                "val_auroc": r["val_auroc_plain"],
                "val_auprc": r["val_auprc_plain"],
                "val_ece": r["val_ece"],
                "best_epoch": r["best_epoch"],
                "train_min": r["train_minutes"],
            }
            for r in rows
        ]
    )
    summary = pd.DataFrame(
        [
            {"fold": "Mean", **df.drop(columns="fold").mean().to_dict()},
            {"fold": "Std", **df.drop(columns="fold").std(ddof=1).to_dict()},
        ]
    )
    out = pd.concat([df, summary], ignore_index=True)
    out.to_csv(cfg.work("reports") / f"cv_{arch}_g{float(gamma):g}.csv", index=False)
    print(f"\n[{arch}, gamma={gamma:g}] 5-fold cross-validation")
    print(out.round(4).to_string(index=False))
    return out


def run_gamma_experiment(cfg: Config, meta: pd.DataFrame, arch="densenet121"):
    """Train the baseline with several gamma values on cfg.gamma_folds and pick the best by val
    AUROC."""
    rows = []
    for g in cfg.gamma_candidates:
        res = [train_fold(cfg, meta, arch, f, g) for f in cfg.gamma_folds]
        rows.append(
            {
                "gamma": g,
                "mean_auroc": np.mean([r["val_auroc_plain"] for r in res]),
                "mean_auprc": np.mean([r["val_auprc_plain"] for r in res]),
                "ece": np.mean([r["val_ece"] for r in res]),
                "interpretation": "",
            }
        )
    df = pd.DataFrame(rows)
    df["delta_auroc_vs_gamma0"] = (
        df["mean_auroc"] - df.loc[df["gamma"] == 0, "mean_auroc"].values[0]
        if (df["gamma"] == 0).any()
        else np.nan
    )
    df.to_csv(cfg.work("reports") / "gamma_experiment.csv", index=False)
    best = float(df.loc[df["mean_auroc"].idxmax(), "gamma"])
    (cfg.work("reports") / "best_gamma.json").write_text(json.dumps({"best_gamma": best}))
    print(df.round(4).to_string(index=False))
    print(f"\nBest gamma by validation AUROC: {best:g}")
    return df, best
