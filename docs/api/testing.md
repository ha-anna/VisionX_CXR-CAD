# Testing and verification
[English](testing.md) | [한국어](testing.ko.md)
Use synthetic fixtures or non-identifiable permitted samples. See [tests README](../../tests/README.md).

```bash
make format-check
python -m ruff check .
make typecheck
make test
```

[CI](../../.github/workflows/ci.yaml) runs Ruff lint and formatting, pytest and mypy on every pull request to `main` and before each deployment; deployment stops if any check fails. Tests use synthetic images and a random-weight DenseNet bundle (CPU PyTorch in CI). They cover a two-architecture bundle (fold and architecture averaging, flipped-image averaging, temperature scaling and per-label cutoffs), per-client and per-dashboard-viewer rate windows, IPv6 /64 grouping, endpoint independence, the shared inference slot (busy 503, validation before the slot), image formats, bytes and dimensions, API response schemas and error codes, preprocessing and label encoding. They do not load the full production ensemble; the deployment workflow checks its scores for the sample X-ray with `python -m src.models.score_check` before the new image goes live.

## Production smoke checks

Set variables and define `compose` as in [configuration](configuration.md).

```bash
curl -i "${API_URL}/health"
compose exec -T api id
compose logs --tail=100 api
```

Inspect runtime security without printing environment values:

```bash
docker inspect "$(compose ps -q api)" --format 'User={{.Config.User}} SecurityOpt={{json .HostConfig.SecurityOpt}} CapDrop={{json .HostConfig.CapDrop}} LogConfig={{json .HostConfig.LogConfig}}'
```

Run normal dashboard prediction, finding selection, Grad-CAM and replacement. For a controlled rate test during an idle period, send empty POSTs up to the configured allowance plus one; expect 422 then 429. Wait for the configured window to expire. For invalid image rejection, send a temporary text file as multipart `file`; expect 400. For oversized body rejection, send a temporary dummy file larger than the configured Caddy limit; expect 413. Clean up fixtures. Do not run aggressive load tests against production.

## Historical record — 2026-12-04

The results below were recorded during the earlier deployment discussion. They are not a fresh verification of the current checkout or live services. Rerun the relevant checks and record the application commit and model revision for each release.

| Check | Observed result |
|---|---|
| Ruff and mypy | Passed (27 source files for mypy) |
| Pytest | 15 passed: 6 rate, 1 guard, 8 uploads |
| HTTPS health | 200, model_loaded true |
| Runtime user | UID/GID 10001 |
| Checkpoint readability | Verified |
| Container security | no-new-privileges, ALL capabilities dropped |
| Log rotation | 10 MB × 3 |
| Busy popup and Grad-CAM request | 503 observed |
| Prediction quota | 10 empty requests returned 422; next two 429 |
| Invalid image | 400 |
| 12 MiB request | 413 from Caddy |
| External monitor | Up, reported by operator |

Normal prediction/Grad-CAM workflow was discussed as functional; no separate full smoke-test transcript was supplied. Grad-CAM quota, independent API byte limit, unsupported formats and dimensions were not independently exercised in production. The historical configuration was 10 MiB file limit, 11 MB proxy limit, 8192 width/height, 16 million pixels, 10 prediction and 20 Grad-CAM requests per 60 seconds, one shared slot and 10-second busy retry. Consult current source for live values.

Follow-up: add production-image startup and dashboard response contract tests, record application and artifact revisions with results.
