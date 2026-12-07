"""Evaluation metrics: AUROC/AUPRC, calibration (ECE/MCE) and operating points."""

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve


def per_class_auroc(y, p, min_pos=1):
    out = np.full(y.shape[1], np.nan)
    for c in range(y.shape[1]):
        n_pos = int(y[:, c].sum())
        n_neg = len(y) - n_pos
        if n_pos >= min_pos and n_neg >= min_pos:
            out[c] = roc_auc_score(y[:, c], p[:, c])
    return out


def per_class_auprc(y, p, min_pos=1):
    out = np.full(y.shape[1], np.nan)
    for c in range(y.shape[1]):
        n_pos = int(y[:, c].sum())
        n_neg = len(y) - n_pos
        if n_pos >= min_pos and n_neg >= min_pos:
            out[c] = average_precision_score(y[:, c], p[:, c])
    return out


def binary_ece(y, p, n_bins=15):
    """Expected / maximum calibration error for one binary problem (positive-class probability)."""
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ids = np.clip(np.digitize(p, edges[1:-1]), 0, n_bins - 1)
    ece, mce = 0.0, 0.0
    for b in range(n_bins):
        m = ids == b
        if m.any():
            gap = abs(y[m].mean() - p[m].mean())
            ece += m.mean() * gap
            mce = max(mce, gap)
    return ece, mce


def per_class_ece(y, p, n_bins=15):
    ece = np.zeros(y.shape[1])
    mce = np.zeros(y.shape[1])
    for c in range(y.shape[1]):
        ece[c], mce[c] = binary_ece(y[:, c], p[:, c], n_bins)
    return ece, mce


def youden_threshold(y, p):
    fpr, tpr, thr = roc_curve(y, p, drop_intermediate=False)
    return float(thr[np.argmax(tpr - fpr)])


def threshold_at_sensitivity(y, p, target=0.90):
    """Highest threshold whose sensitivity is >= target."""
    fpr, tpr, thr = roc_curve(y, p, drop_intermediate=False)
    idx = np.where(tpr >= target)[0][0]
    return float(thr[idx])


def threshold_at_specificity(y, p, target=0.90):
    """Lowest threshold whose specificity is >= target (i.e. highest sensitivity)."""
    fpr, tpr, thr = roc_curve(y, p, drop_intermediate=False)
    idx = np.where(fpr <= 1.0 - target)[0][-1]
    return float(thr[idx])


def spec_at_sens(y, p, target=0.90):
    fpr, tpr, _ = roc_curve(y, p, drop_intermediate=False)
    idx = np.where(tpr >= target)[0][0]
    return float(1.0 - fpr[idx])


def sens_at_spec(y, p, target=0.90):
    fpr, tpr, _ = roc_curve(y, p, drop_intermediate=False)
    idx = np.where(fpr <= 1.0 - target)[0][-1]
    return float(tpr[idx])


def confusion_metrics(y, p, thr):
    pred = p >= thr
    tp = int(((pred == 1) & (y == 1)).sum())
    fp = int(((pred == 1) & (y == 0)).sum())
    tn = int(((pred == 0) & (y == 0)).sum())
    fn = int(((pred == 0) & (y == 1)).sum())
    return {
        "sensitivity": tp / max(tp + fn, 1),
        "specificity": tn / max(tn + fp, 1),
        "ppv": tp / (tp + fp) if (tp + fp) else np.nan,
        "npv": tn / (tn + fn) if (tn + fn) else np.nan,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
    }
