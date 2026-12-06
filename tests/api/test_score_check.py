import json
import shutil

import pytest

from src.models import score_check
from src.models.score_check import TOLERANCE, differences, sample_scores


@pytest.fixture
def expected_dir(tmp_path, monkeypatch, bundle_dir):
    """Run the check against the tiny test bundle, saving expected scores in a temporary folder."""
    folder = tmp_path / "expected_scores"
    monkeypatch.setattr(score_check, "EXPECTED_DIR", folder)
    monkeypatch.setattr(score_check, "load_dotenv", lambda *args: None)
    monkeypatch.setenv("MODEL_BUNDLE_DIR", str(bundle_dir))
    return folder


def test_record_then_check_passes(expected_dir, bundle_dir, capsys):
    assert score_check.main(["--record"]) == 0
    saved = json.loads((expected_dir / f"{bundle_dir.name}.json").read_text(encoding="utf-8"))
    assert len(saved["scores"]) == 14

    assert score_check.main([]) == 0
    assert "PASS" in capsys.readouterr().out


def test_check_fails_when_a_score_moved(expected_dir, bundle_dir, capsys):
    score_check.main(["--record"])
    path = expected_dir / f"{bundle_dir.name}.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    label = sorted(saved["scores"])[0]
    saved["scores"][label] += 10 * TOLERANCE
    path.write_text(json.dumps(saved), encoding="utf-8")

    assert score_check.main([]) == 1
    assert f"FAIL  {label}" in capsys.readouterr().out


def test_check_fails_without_recorded_scores(expected_dir, capsys):
    assert score_check.main([]) == 1
    assert "--record" in capsys.readouterr().out


def test_a_changed_calibration_is_caught(bundle_dir, tmp_path):
    before = sample_scores(bundle_dir)

    changed = tmp_path / "bundle"
    shutil.copytree(bundle_dir, changed)
    config_path = changed / "inference_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["temperatures"] = dict.fromkeys(config["temperatures"], 0.1)  # logits x 10
    config_path.write_text(json.dumps(config), encoding="utf-8")

    assert differences(sample_scores(changed), before)


def test_differences():
    expected = {"a": 0.5, "b": 0.2}

    assert differences({"a": 0.5 + TOLERANCE / 2, "b": 0.2}, expected) == []
    assert differences({"a": 0.5 + 2 * TOLERANCE, "b": 0.2}, expected) == [
        "a: 0.502000, expected 0.500000"
    ]
    assert differences({"a": float("nan"), "b": 0.2}, expected) == ["a: nan, expected 0.500000"]
    assert differences({"a": 0.5, "c": 0.2}, expected) == [
        "labels differ: missing ['b'], unexpected ['c']"
    ]
