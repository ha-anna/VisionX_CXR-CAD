"""NIH metadata (src/data/dataset.py build_metadata): the multi-hot labels the models train on.

build_metadata encodes "Finding Labels" with encode_labels (tests/data/test_labels.py), so the
label encoding the brief asks to test is the one the training pipeline uses. Synthetic rows and
empty image files only.
"""

import numpy as np
import pandas as pd
import pytest

from src.config import DISEASES, Config
from src.data import labels
from src.data.dataset import build_metadata
from src.data.labels import encode_labels

COLUMNS = [
    "Image Index",
    "Finding Labels",
    "Patient ID",
    "Patient Age",
    "Patient Gender",
    "View Position",
]
ROWS = [
    ("00000001_000.png", "Cardiomegaly", 1, 58, "M", "PA"),
    ("00000001_001.png", "Cardiomegaly|Emphysema", 1, 58, "M", "PA"),
    ("00000002_000.png", "No Finding", 2, 81, "M", "PA"),
    ("00000003_000.png", "Hernia|Infiltration|Effusion", 3, 74, "F", "AP"),
    ("00000004_000.png", "Pleural_Thickening", 4, 45, "F", "PA"),
]


def metadata(tmp_path, rows=ROWS, missing=()):
    """build_metadata on a small NIH-style folder: Data_Entry_2017.csv and the image files."""
    root = tmp_path / "nih"
    images = root / "images_001" / "images"
    images.mkdir(parents=True)
    pd.DataFrame(rows, columns=COLUMNS).to_csv(root / "Data_Entry_2017.csv", index=False)
    for image, *_ in rows:
        if image not in missing:
            (images / image).write_bytes(b"")  # only the file names are indexed
    cfg = Config(
        nih_root=str(root), work_dir=str(tmp_path / "work"), local_cache_dir=str(tmp_path / "cache")
    )
    return build_metadata(cfg), cfg


def test_training_and_the_encoder_use_the_same_label_order():
    assert list(DISEASES) == list(labels.DISEASES)


def test_findings_are_multi_hot_encoded_with_encode_labels(tmp_path):
    meta, _ = metadata(tmp_path)

    expected = np.stack([encode_labels(value) for value in meta["labels"]])

    np.testing.assert_array_equal(meta[DISEASES].to_numpy(), expected)
    row = meta.set_index("image").loc["00000003_000.png"]
    assert {d for d in DISEASES if row[d] == 1} == {"Hernia", "Infiltration", "Effusion"}


def test_no_finding_has_its_own_column_and_no_findings(tmp_path):
    meta, _ = metadata(tmp_path)
    normal = meta["labels"] == "No Finding"

    assert meta.loc[normal, "No Finding"].eq(1).all()
    assert meta.loc[normal, DISEASES].eq(0).all().all()
    assert meta.loc[~normal, "No Finding"].eq(0).all()


@pytest.mark.parametrize("bad", ["Cardiomegally", "No Finding|Effusion"])
def test_a_misspelled_or_contradictory_label_stops_the_run(tmp_path, bad):
    """The old inline encoding dropped these silently and trained on wrong labels."""
    rows = [*ROWS, ("00000005_000.png", bad, 5, 60, "F", "PA")]

    with pytest.raises(ValueError):
        metadata(tmp_path, rows)


def test_ages_image_paths_and_row_indexes(tmp_path):
    meta, _ = metadata(tmp_path, missing={"00000004_000.png"})

    assert meta["age"].tolist() == [58, 58, 81, 74, 45]
    assert meta["path"].isna().tolist() == [False, False, False, False, True]
    assert meta["idx"].tolist() == list(range(len(ROWS)))


def test_the_saved_metadata_is_reused(tmp_path):
    first, cfg = metadata(tmp_path)

    again = build_metadata(cfg)  # reads meta/meta_raw.csv instead of the NIH folder

    pd.testing.assert_frame_equal(again, first, check_dtype=False)
