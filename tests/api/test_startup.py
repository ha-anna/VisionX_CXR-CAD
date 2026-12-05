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
