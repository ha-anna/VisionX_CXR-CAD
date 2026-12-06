"""Data preparation: metadata, cached 224x224 arrays, quality filter, patient-wise splits,
class statistics, CLAHE visibility analysis and the Dataset class."""

import os
import shutil
from multiprocessing import Pool
from pathlib import Path

import cv2
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import torch
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from torch.utils.data import Dataset
from tqdm.auto import tqdm

from src.config import DISEASES, Config
from src.data.labels import encode_labels

matplotlib.rcParams["figure.dpi"] = 110


# --------------------------------------------------------------------------- preprocessing
def load_and_preprocess(path, size, use_clahe, clip, tile):
    """Read a grayscale image. Returns (raw_resized, model_ready) uint8 arrays or (None, None)."""
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        return None, None
    raw_small = cv2.resize(img, (size, size), interpolation=cv2.INTER_AREA)
    if not use_clahe:
        return raw_small, raw_small
    img = cv2.createCLAHE(clipLimit=clip, tileGridSize=(tile, tile)).apply(img)
    return raw_small, cv2.resize(img, (size, size), interpolation=cv2.INTER_AREA)


def _process(args):
    i, path, size, use_clahe, clip, tile = args
    raw, out = (
        load_and_preprocess(path, size, use_clahe, clip, tile)
        if isinstance(path, str)
        else (None, None)
    )
    if raw is None:
        return i, None, np.nan, np.nan
    return i, out, float(raw.mean()), float(raw.std())


def build_metadata(cfg: Config) -> pd.DataFrame:
    out = cfg.work("meta") / "meta_raw.csv"
    if out.exists():
        return pd.read_csv(out)
    csvs = sorted(Path(cfg.nih_root).rglob("Data_Entry_2017*.csv"))
    if not csvs:
        raise FileNotFoundError(f"Data_Entry_2017.csv not found under {cfg.nih_root}")
    df = pd.read_csv(csvs[0]).rename(
        columns={
            "Image Index": "image",
            "Finding Labels": "labels",
            "Patient ID": "patient_id",
            "Patient Age": "age",
            "Patient Gender": "sex",
            "View Position": "view",
        }
    )
    df = df[["image", "labels", "patient_id", "age", "sex", "view"]].copy()
    df["age"] = pd.to_numeric(df["age"].astype(str).str.extract(r"(\d+)")[0], errors="coerce")
    print("Indexing image files (one-off, may take a few minutes)...")
    paths = {p.name: str(p) for p in Path(cfg.nih_root).rglob("*.png")}
    df["path"] = df["image"].map(paths)
    n_missing = int(df["path"].isna().sum())
    print(f"[Preprocessing] Loaded metadata for {len(df):,} images, missing files: {n_missing}")
    # Multi-hot labels from the tested encoder: "No Finding" gives all zeros, and an unknown or
    # misspelled name stops the run instead of being dropped silently.
    encoded = [encode_labels(labels, DISEASES) for labels in df["labels"]]
    df[DISEASES] = np.stack(encoded).astype(int)
    df["No Finding"] = (df["labels"] == "No Finding").astype(int)
    df["idx"] = np.arange(len(df))
    df.to_csv(out, index=False)
    return df


def ensure_local_cache(cfg: Config):
    if not cfg.cache_path_local.exists():
        print("Copying cache from Drive to local disk...")
        shutil.copy(cfg.cache_path_drive, cfg.cache_path_local)


def build_cache(meta: pd.DataFrame, cfg: Config, num_workers=None) -> pd.DataFrame:
    """Resize (+CLAHE) every image once into a uint8 .npy array; also records brightness stats."""
    stats_path = cfg.work("meta") / "quality_stats.csv"
    if stats_path.exists() and cfg.cache_path_drive.exists():
        ensure_local_cache(cfg)
        return pd.read_csv(stats_path)
    n, s = len(meta), cfg.img_size
    arr = np.lib.format.open_memmap(
        cfg.cache_path_local, mode="w+", dtype=np.uint8, shape=(n, s, s)
    )
    mean = np.full(n, np.nan)
    std = np.full(n, np.nan)
    jobs = (
        (int(i), p, s, cfg.use_clahe, cfg.clahe_clip, cfg.clahe_tile)
        for i, p in zip(meta["idx"], meta["path"])
    )
    with Pool(num_workers or os.cpu_count() or 2) as pool:
        for i, img, m, sd in tqdm(pool.imap(_process, jobs, chunksize=32), total=n, desc="caching"):
            if img is not None:
                arr[i] = img
            mean[i], std[i] = m, sd
    arr.flush()
    del arr
    stats = pd.DataFrame({"idx": meta["idx"].values, "mean_int": mean, "std_int": std})
    shutil.copy(cfg.cache_path_local, cfg.cache_path_drive)
    stats.to_csv(stats_path, index=False)
    return stats


def apply_quality_filter(meta: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    meta = meta.copy()
    unreadable = meta["mean_int"].isna()
    too_dark = meta["mean_int"] < cfg.bright_min
    too_bright = meta["mean_int"] > cfg.bright_max
    low_contrast = meta["std_int"] < cfg.std_min
    meta["keep"] = ~(unreadable | too_dark | too_bright | low_contrast)
    lines = [
        f"[Quality Filter] thresholds: mean in [{cfg.bright_min}, "
        f"{cfg.bright_max}], std >= {cfg.std_min}",
        f"  unreadable / missing: {int(unreadable.sum())}",
        f"  too dark:             {int(too_dark.sum())}",
        f"  too bright:           {int(too_bright.sum())}",
        f"  low contrast:         {int(low_contrast.sum())}",
        f"  TOTAL filtered:       {int((~meta['keep']).sum())} of {len(meta)}",
    ]
    print("\n".join(lines))
    (cfg.work("reports") / "quality_filter_report.txt").write_text("\n".join(lines))
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.5))
    ax[0].hist(meta["mean_int"].dropna(), bins=100)
    ax[0].axvline(cfg.bright_min, c="r")
    ax[0].axvline(cfg.bright_max, c="r")
    ax[0].set_title("Mean intensity (raw, resized)")
    ax[1].hist(meta["std_int"].dropna(), bins=100)
    ax[1].axvline(cfg.std_min, c="r")
    ax[1].set_title("Intensity std")
    fig.tight_layout()
    fig.savefig(cfg.work("reports") / "quality_filter_hist.png")
    plt.show()
    return meta


# --------------------------------------------------------------------------- splitting
def make_splits(meta: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """85/15 patient-wise train/test, then patient-wise GroupKFold inside the train part."""
    m = meta[meta["keep"]].copy().reset_index(drop=True)
    gss = GroupShuffleSplit(n_splits=1, test_size=cfg.test_size, random_state=cfg.seed)
    _, test_pos = next(gss.split(m, groups=m["patient_id"]))
    m["split"] = "train"
    m.loc[test_pos, "split"] = "test"
    m["fold"] = -1
    tr = m[m["split"] == "train"]
    gkf = GroupKFold(n_splits=cfg.n_folds)
    fold_ids = np.full(len(tr), -1)
    for f, (_, va) in enumerate(gkf.split(tr, groups=tr["patient_id"])):
        fold_ids[va] = f
    m.loc[tr.index, "fold"] = fold_ids
    return m


def leakage_check(meta: pd.DataFrame, cfg: Config) -> str:
    tr = meta[meta["split"] == "train"]
    te = meta[meta["split"] == "test"]
    lines = [
        f"[Preprocessing] Total patients: {meta['patient_id'].nunique():,}, images: {len(meta):,}",
        f"[Preprocessing] Train: {tr['patient_id'].nunique():,} patients ({len(tr):,} images)",
        f"[Preprocessing] Test:  {te['patient_id'].nunique():,} patients ({len(te):,} images)",
        "[Data Leakage Check]",
    ]
    ok = True
    inter = set(tr["patient_id"]) & set(te["patient_id"])
    ok &= len(inter) == 0
    lines.append(f"  Train ∩ Test: {len(inter)} [{'PASS' if not inter else 'FAIL'}]")
    for f in range(cfg.n_folds):
        a = set(tr.loc[tr["fold"] != f, "patient_id"])
        b = set(tr.loc[tr["fold"] == f, "patient_id"])
        inter = a & b
        ok &= len(inter) == 0
        lines.append(
            f"  Fold {f}: train patients {len(a):,} | val patients {len(b):,} | "
            f"intersection {len(inter)} [{'PASS' if not inter else 'FAIL'}]"
        )
    lines.append("-> No data leakage confirmed" if ok else "-> LEAKAGE DETECTED")
    text = "\n".join(lines)
    print(text)
    (cfg.work("reports") / "leakage_check.txt").write_text(text)
    assert ok, "patient leakage detected"
    return text


def prevalence_table(meta: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    tr = meta[meta["split"] == "train"]
    rows = []
    for d in DISEASES + ["No Finding"]:
        cnt = int(meta[d].sum())
        pos_tr = int(tr[d].sum())
        rows.append(
            {
                "disease": d,
                "count": cnt,
                "prevalence_%": 100 * cnt / len(meta),
                "train_count": pos_tr,
                "pos_weight_ratio(neg/pos)": (len(tr) - pos_tr) / max(pos_tr, 1)
                if d != "No Finding"
                else np.nan,
            }
        )
    df = pd.DataFrame(rows).sort_values("count", ascending=False)
    df.to_csv(cfg.work("reports") / "prevalence_table.csv", index=False)
    return df


def plot_cooccurrence(meta: pd.DataFrame, cfg: Config):
    y = meta[DISEASES].values.astype(int)
    co = y.T @ y
    fig, ax = plt.subplots(figsize=(11, 9))
    sns.heatmap(
        np.log1p(co),
        annot=co,
        fmt="d",
        cmap="viridis",
        xticklabels=DISEASES,
        yticklabels=DISEASES,
        cbar_kws={"label": "log(1 + count)"},
        ax=ax,
        annot_kws={"size": 7},
    )
    ax.set_title("Disease co-occurrence (image counts; diagonal = prevalence count)")
    fig.tight_layout()
    fig.savefig(cfg.work("reports") / "cooccurrence_heatmap.png")
    plt.show()
    pd.DataFrame(co, index=DISEASES, columns=DISEASES).to_csv(
        cfg.work("reports") / "cooccurrence_matrix.csv"
    )


def prepare_dataset(cfg: Config) -> pd.DataFrame:
    """Full pipeline: metadata -> cache -> quality filter -> splits -> reports. Idempotent."""
    final_path = cfg.work("meta") / "meta.csv"
    if final_path.exists():
        meta = pd.read_csv(final_path)
        ensure_local_cache(cfg)
    else:
        meta = build_metadata(cfg)
        stats = build_cache(meta, cfg)
        meta = apply_quality_filter(meta.merge(stats, on="idx"), cfg)
        meta = make_splits(meta, cfg)
        meta.to_csv(final_path, index=False)
    leakage_check(meta, cfg)
    print(prevalence_table(meta, cfg).round(3).to_string(index=False))
    plot_cooccurrence(meta, cfg)
    return meta


# --------------------------------------------------------------------------- dataset
class CXRDataset(Dataset):
    """Reads uint8 (H, W) images from a cached .npy file (or an in-memory array)."""

    def __init__(self, source, idx, labels):
        self.source = source
        self.idx = np.asarray(idx)
        self.labels = np.asarray(labels, dtype=np.float32)
        self.arr = source if isinstance(source, np.ndarray) else None

    def __len__(self):
        return len(self.idx)

    def __getitem__(self, i):
        if self.arr is None:
            self.arr = np.load(self.source, mmap_mode="r")
        x = torch.from_numpy(np.ascontiguousarray(self.arr[self.idx[i]]))
        return x, torch.from_numpy(self.labels[i])


# --------------------------------------------------------------------------- CLAHE analysis
def _entropy(img):
    hist = np.bincount(img.ravel(), minlength=256).astype(float)
    p = hist / hist.sum()
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())


def _lesion_cnr(img, box):
    """Contrast-to-noise ratio of the lesion box against a surrounding ring."""
    x, y, w, h = [int(v) for v in box]
    H, W = img.shape
    pad = max(w, h) // 2
    y0, y1, x0, x1 = max(0, y - pad), min(H, y + h + pad), max(0, x - pad), min(W, x + w + pad)
    region = img[y0:y1, x0:x1].astype(float)
    mask = np.ones(region.shape, bool)
    mask[y - y0 : y - y0 + h, x - x0 : x - x0 + w] = False
    inside = img[y : y + h, x : x + w].astype(float)
    ring = region[mask]
    return abs(inside.mean() - ring.mean()) / (ring.std() + 1e-6)


def clahe_visibility_analysis(
    meta: pd.DataFrame, cfg: Config, diseases=("Nodule", "Effusion", "Cardiomegaly"), n_figures=3
):
    """Quantify and visualise lesion visibility before/after CLAHE.
    Uses BBox_List_2017.csv (lesion boxes) if present, otherwise global contrast metrics only."""
    reports = cfg.work("reports")
    bbox_files = sorted(Path(cfg.nih_root).rglob("BBox_List_2017*.csv"))
    paths = dict(zip(meta["image"], meta["path"]))
    clahe = cv2.createCLAHE(clipLimit=cfg.clahe_clip, tileGridSize=(cfg.clahe_tile, cfg.clahe_tile))
    rows, shown = [], {d: 0 for d in diseases}
    figs = []
    if bbox_files:
        bb = pd.read_csv(bbox_files[0]).iloc[:, :6]
        bb.columns = ["image", "finding", "x", "y", "w", "h"]
        bb = bb[bb["finding"].isin(diseases) & bb["image"].isin(paths)]
        items: list = [(r.image, r.finding, (r.x, r.y, r.w, r.h)) for r in bb.itertuples()]
    else:
        print("BBox_List_2017.csv not found: using global contrast metrics on random samples")
        rng = np.random.RandomState(cfg.seed)
        items = []
        for d in diseases:
            names = meta.loc[meta[d] == 1, "image"].values
            items += [
                (n, d, None) for n in rng.choice(names, size=min(40, len(names)), replace=False)
            ]
    for name, d, box in tqdm(items, desc="CLAHE analysis"):
        img = cv2.imread(paths[name], cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        after = clahe.apply(img)
        if box is not None:
            before_v, after_v, metric = _lesion_cnr(img, box), _lesion_cnr(after, box), "lesion CNR"
        else:
            before_v, after_v, metric = float(img.std()), float(after.std()), "global RMS contrast"
        ratio = after_v / (before_v + 1e-9)
        verdict = "Improved" if ratio > 1.05 else ("Worse" if ratio < 0.95 else "Unchanged")
        rows.append(
            {
                "image": name,
                "disease": d,
                "metric": metric,
                "before": before_v,
                "after": after_v,
                "ratio": ratio,
                "entropy_before": _entropy(img),
                "entropy_after": _entropy(after),
                "assessment": verdict,
            }
        )
        if shown[d] < n_figures:
            shown[d] += 1
            figs.append((name, d, box, img, after))
    df = pd.DataFrame(rows)
    df.to_csv(reports / "clahe_per_image.csv", index=False)
    summary = (
        df.groupby("disease")
        .agg(
            n=("image", "count"),
            before=("before", "mean"),
            after=("after", "mean"),
            pct_improved=("assessment", lambda s: 100 * (s == "Improved").mean()),
            pct_unchanged=("assessment", lambda s: 100 * (s == "Unchanged").mean()),
            pct_worse=("assessment", lambda s: 100 * (s == "Worse").mean()),
        )
        .reset_index()
    )
    summary.to_csv(reports / "clahe_summary.csv", index=False)
    print(f"Settings: clipLimit={cfg.clahe_clip}, tileGridSize=({cfg.clahe_tile},{cfg.clahe_tile})")
    print(summary.round(3).to_string(index=False))
    fig, axes = plt.subplots(len(figs), 2, figsize=(8, 4 * len(figs)))
    axes = np.atleast_2d(axes)
    for r, (name, d, box, before, after) in enumerate(figs):
        for c, (im, title) in enumerate([(before, "Before CLAHE"), (after, "After CLAHE")]):
            axes[r, c].imshow(im, cmap="gray")
            if box is not None:
                x, y, w, h = box
                axes[r, c].add_patch(plt.Rectangle((x, y), w, h, fill=False, ec="red", lw=1.5))
            axes[r, c].set_title(f"{d} | {name} | {title}", fontsize=8)
            axes[r, c].axis("off")
    fig.tight_layout()
    fig.savefig(reports / "clahe_examples.png")
    plt.show()
    return df, summary
