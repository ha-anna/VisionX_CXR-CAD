"""The patient-wise split and the leakage check (src/data/dataset.py).

The brief requires that no patient's images appear in two sets. NIH ChestX-ray14 has up to
hundreds of follow-up images per patient, so an image-level split would leak. Synthetic
patient IDs only.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.config import Config
from src.data.dataset import leakage_check, make_splits


@pytest.fixture
def cfg(tmp_path):
    # Config() creates its Colab cache folder (/content/...), which CI cannot write.
    return Config(work_dir=str(tmp_path / "work"), local_cache_dir=str(tmp_path / "cache"))


def nih_like(patients=300, seed=0):
    """One row per image: 1 to 5 images per patient, and about 2% failing the quality filter."""
    rng = np.random.default_rng(seed)
    meta = pd.DataFrame(
        {"patient_id": np.repeat(np.arange(1, patients + 1), rng.integers(1, 6, patients))}
    )
    follow_up = meta.groupby("patient_id").cumcount()
    meta["image"] = [f"{p:08d}_{i:03d}.png" for p, i in zip(meta["patient_id"], follow_up)]
    meta["keep"] = rng.random(len(meta)) > 0.02
    return meta


# ---- make_splits ----


def test_every_patient_is_in_one_split_and_one_fold(cfg):
    splits = make_splits(nih_like(), cfg)

    per_patient = splits.groupby("patient_id")[["split", "fold"]].nunique()

    assert (per_patient == 1).all().all()


def test_the_test_set_is_15_percent_of_patients_and_in_no_fold(cfg):
    splits = make_splits(nih_like(), cfg)

    split_of_patient = splits.groupby("patient_id")["split"].first()

    assert (split_of_patient == "test").mean() == pytest.approx(cfg.test_size, abs=0.01)
    assert (splits.loc[splits["split"] == "test", "fold"] == -1).all()


def test_training_patients_fill_all_five_folds_evenly(cfg):
    meta = nih_like()
    splits = make_splits(meta, cfg)

    images_per_fold = splits.loc[splits["split"] == "train", "fold"].value_counts()

    assert sorted(images_per_fold.index) == list(range(cfg.n_folds))
    # GroupKFold balances images; folds differ by at most one patient's worth of images.
    assert images_per_fold.max() - images_per_fold.min() <= meta.groupby("patient_id").size().max()


def test_images_that_failed_the_quality_filter_are_left_out(cfg):
    meta = nih_like()

    splits = make_splits(meta, cfg)

    assert sorted(splits["image"]) == sorted(meta.loc[meta["keep"], "image"])


def test_the_seed_fixes_the_test_set(tmp_path):
    def test_patients(seed):
        cfg = Config(
            work_dir=str(tmp_path / "work"), local_cache_dir=str(tmp_path / "cache"), seed=seed
        )
        splits = make_splits(nih_like(), cfg)
        return set(splits.loc[splits["split"] == "test", "patient_id"])

    assert test_patients(42) == test_patients(42)
    assert test_patients(42) != test_patients(7)


# ---- leakage_check ----


def report(cfg):
    return (Path(cfg.work_dir) / "reports" / "leakage_check.txt").read_text()


def test_a_patient_wise_split_passes_and_the_report_is_saved(cfg):
    text = leakage_check(make_splits(nih_like(), cfg), cfg)

    assert "No data leakage confirmed" in text
    assert report(cfg) == text


def patient_with_several_training_images(splits):
    train = splits[splits["split"] == "train"]
    patient = train["patient_id"].value_counts().index[0]
    return train.index[train["patient_id"] == patient]


def test_a_patient_in_train_and_test_stops_the_run(cfg):
    splits = make_splits(nih_like(), cfg)
    splits.loc[patient_with_several_training_images(splits)[0], "split"] = "test"

    with pytest.raises(AssertionError, match="leakage"):
        leakage_check(splits, cfg)
    assert "Train ∩ Test: 1 [FAIL]" in report(cfg)
    assert "LEAKAGE DETECTED" in report(cfg)


def test_a_patient_in_two_folds_stops_the_run(cfg):
    splits = make_splits(nih_like(), cfg)
    row = patient_with_several_training_images(splits)[0]
    splits.loc[row, "fold"] = (splits.loc[row, "fold"] + 1) % cfg.n_folds

    with pytest.raises(AssertionError, match="leakage"):
        leakage_check(splits, cfg)
    assert "LEAKAGE DETECTED" in report(cfg)


def test_an_image_level_random_split_would_leak(cfg):
    """Why the split groups by patient: at random, follow-up images land on both sides."""
    rng = np.random.default_rng(0)
    meta = nih_like()
    meta = meta[meta["keep"]].reset_index(drop=True)
    meta["split"] = np.where(rng.random(len(meta)) < cfg.test_size, "test", "train")
    meta["fold"] = np.where(meta["split"] == "train", rng.integers(0, cfg.n_folds, len(meta)), -1)

    with pytest.raises(AssertionError, match="leakage"):
        leakage_check(meta, cfg)
