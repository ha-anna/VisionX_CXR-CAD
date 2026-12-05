import json
import shutil

import pytest
from fastapi.testclient import TestClient

import src.api.main as api_main


def test_startup_rejects_bundle_with_other_labels(bundle_dir, tmp_path, monkeypatch):
    bad = tmp_path / "bundle"
    shutil.copytree(bundle_dir, bad)
    config_path = bad / "inference_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["class_names"] = [*config["class_names"][:-1], "Broken_Bone"]
    config_path.write_text(json.dumps(config), encoding="utf-8")

    monkeypatch.setenv("MODEL_BUNDLE_DIR", str(bad))
    with pytest.raises(ValueError, match="labels must match"):
        with TestClient(api_main.app):
            pass


def test_startup_rejects_a_negative_temperature(bundle_dir, tmp_path, monkeypatch):
    bad = tmp_path / "bundle"
    shutil.copytree(bundle_dir, bad)
    config_path = bad / "inference_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["temperatures"][config["class_names"][0]] = -0.7
    config_path.write_text(json.dumps(config), encoding="utf-8")

    monkeypatch.setenv("MODEL_BUNDLE_DIR", str(bad))
    with pytest.raises(ValueError, match="temperature"):
        with TestClient(api_main.app):
            pass


def youden(labels, cutoff=0.3):
    return {label: {"Youden J": cutoff} for label in labels}


@pytest.mark.parametrize(
    ("thresholds", "message"),
    [
        (lambda labels: youden(labels[:-1]), "cover every"),  # one label without a cutoff
        (lambda labels: youden(labels, cutoff=1.5), "between 0 and 1"),
        (lambda labels: youden(labels, cutoff="0.3"), "between 0 and 1"),
    ],
)
def test_startup_rejects_invalid_cutoffs(bundle_dir, tmp_path, monkeypatch, thresholds, message):
    bad = tmp_path / "bundle"
    shutil.copytree(bundle_dir, bad)
    config_path = bad / "inference_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["thresholds_calibrated"] = thresholds(config["class_names"])
    config_path.write_text(json.dumps(config), encoding="utf-8")

    monkeypatch.setenv("MODEL_BUNDLE_DIR", str(bad))
    with pytest.raises(ValueError, match=message):
        with TestClient(api_main.app):
            pass
