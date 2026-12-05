# Tests

Automated tests for the code in `src/`. Mirror the `src/` layout, for example `tests/data/test_split.py` for `src/data/`.

Do not use real patient images in tests. Use small synthetic images or generated fixtures.

`tests/models/preprocessing_golden.json` stores a fingerprint of the preprocessing output. If you change preprocessing on purpose, regenerate it with `UPDATE_GOLDEN=1 python -m pytest tests/models/test_preprocessing.py -k golden` and explain the change in the PR.