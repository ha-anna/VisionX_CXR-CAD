[English](README.md) | [한국어](README.ko.md)

# Tests

Automated tests for the code in `src/`. Mirror the `src/` layout, for example `tests/data/test_split.py` for `src/data/`.

Do not use real patient images in tests. Use small synthetic images or generated fixtures.

`tests/models/preprocessing_golden.json` stores a fingerprint of the preprocessing output. If you change preprocessing on purpose, regenerate it with `UPDATE_GOLDEN=1 python -m pytest tests/models/test_preprocessing.py -k golden` and explain the change in the PR.
`tests/models/test_predict_matches_api.py` checks that the standalone script (`src/models/predict.py`, which produced the evaluation results) and the API (`src/models/inference.py` and `/predict`) give the same model input, ensemble scores, calibrated scores, flagged findings and Top-1 for the same input. It reads two configs: `tests/models/data/final_config.json` from the training run, and `tests/models/data/inference_config.json`, a copy of the deployed bundle's config. If you deploy a new model bundle, replace both files with the new ones.
