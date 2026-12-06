"""Check that a model bundle still gives its recorded scores for the sample X-ray.

The deploy workflow runs this in the newly built image before it replaces the running API, so
a different bundle, a preprocessing change or a library upgrade cannot change predictions
unnoticed.

Usage, from the project root (MODEL_BUNDLE_DIR selects the bundle, as for the API):
    python -m src.models.score_check            # compare; exit 1 on any difference
    python -m src.models.score_check --record   # save the current scores as expected
"""

import argparse
import json
import math
import os
import sys
from pathlib import Path
from threading import Lock

from dotenv import load_dotenv

from src.models.inference import analyze_ensemble, load_ensemble_models, validate_temperatures

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_IMAGE = PROJECT_ROOT / "src/dashboard/components/viewer/assets/sample-xray.png"
EXPECTED_DIR = PROJECT_ROOT / "configs" / "expected_scores"
# Allows small floating-point differences between CPUs. A changed model, preprocessing step or
# calibration moves scores much further than this.
TOLERANCE = 1e-3


def expected_path(bundle_dir: Path) -> Path:
    return EXPECTED_DIR / f"{bundle_dir.name}.json"


def sample_scores(bundle_dir: Path, image: Path = SAMPLE_IMAGE) -> dict[str, float]:
    """Calibrated scores for the sample image, through the same code path as /predict."""
    config, models = load_ensemble_models(bundle_dir)
    validate_temperatures(config)
    scores, _, _ = analyze_ensemble(
        image.read_bytes(), config, models, Lock(), include_heatmap=False
    )
    return scores


def differences(
    actual: dict[str, float], expected: dict[str, float], tolerance: float = TOLERANCE
) -> list[str]:
    """Readable lines for every label that is missing, unexpected or off by more than tolerance."""
    problems = []
    missing, unexpected = sorted(set(expected) - set(actual)), sorted(set(actual) - set(expected))
    if missing or unexpected:
        problems.append(f"labels differ: missing {missing}, unexpected {unexpected}")
    for label in sorted(set(actual) & set(expected)):
        score, wanted = actual[label], expected[label]
        if not (math.isfinite(score) and abs(score - wanted) <= tolerance):
            problems.append(f"{label}: {score:.6f}, expected {wanted:.6f}")
    return problems


def bundle_from_environment() -> Path:
    """The bundle the API would load: MODEL_BUNDLE_DIR, relative paths from the project root."""
    bundle = Path(os.getenv("MODEL_BUNDLE_DIR", "models/test")).expanduser()
    return (bundle if bundle.is_absolute() else PROJECT_ROOT / bundle).resolve()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--record", action="store_true", help="save the current scores")
    args = parser.parse_args(argv)

    load_dotenv(PROJECT_ROOT / ".env")
    bundle = bundle_from_environment()
    scores = sample_scores(bundle)
    path = expected_path(bundle)

    if args.record:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"scores": scores}, indent=2) + "\n", encoding="utf-8")
        print(f"Recorded {len(scores)} scores for {bundle.name} in {path}")
        return 0

    if not path.is_file():
        print(f"FAIL  No expected scores for {bundle.name}: record them with --record and commit")
        print(f"      {path}")
        return 1

    expected = json.loads(path.read_text(encoding="utf-8"))["scores"]
    problems = differences(scores, expected)
    for problem in problems:
        print(f"FAIL  {problem}")
    if problems:
        return 1
    print(f"PASS  {bundle.name}: {len(scores)} scores match within {TOLERANCE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
