[English](pipeline-checks.md) | [한국어](pipeline-checks.ko.md)

# Prediction pipeline checks (issue #34)

Checked on 2026-12-04.

## Automated tests (`make test`)

They use small synthetic images and a random-weight model, so they need no checkpoint, GPU or network.

| Area | Tests |
| --- | --- |
| Labels | "No Finding" gives 14 zeros; "Cardiomegaly\|Effusion" gives exactly those two; unknown labels are refused |
| Preprocessing | 3 × 224 × 224, finite values, identical on repeat, same for RGB and grayscale input |
| API answers | `/health` and `/predict` return exactly the fields in `schemas.py`; 14 scores between 0 and 1 |
| Bad uploads | Empty, text, cut-off PNG → 400; GIF → 415; over 10 MB → 413 |
| Formats | PNG and JPEG both work |
| Repeatability | The same image gives the same scores |
| Grad-CAM | The heatmap is a PNG of the uploaded size; works for all 14 findings; an unknown finding → 422 |
| No detections | With cutoffs above every score the answer is valid and nothing is flagged |
| Missing model | The API refuses to start and names the missing file |

## Real-model check (`scripts/smoke_check.py`)

Run against the API with the deployed ensemble `2026_11_23_ensemble` (10 checkpoints, flip TTA), then again after restarting the API.

| Check | Result |
| --- | --- |
| `/health` reports the model loaded | Pass |
| PNG and JPEG predictions return 14 scores | Pass |
| The Grad-CAM image decodes and has the X-ray's size | Pass |
| A text file is refused | Pass (400) |
| 10 repeated predictions give identical scores | Pass |
| Scores identical after an API restart | Pass |

**Speed** on an Apple M4 Pro, CPU only, sample image 1022 × 1098:

| Request | Time |
| --- | --- |
| `/predict` (scores and top-1 Grad-CAM) | median 2.6 s, 95th percentile 2.6 s |
| `/gradcam` for one more finding | 0.12 s |

Run it yourself:

```bash
make api   # in one terminal, with MODEL_BUNDLE_DIR set
python scripts/smoke_check.py --api http://localhost:8000 --image path/to/xray.png
```

## Dashboard

Uploads, service errors, timeouts, retry and empty heatmaps in the dashboard are recorded in the dashboard verification for #72.

## Still open

| Item | Why it is open |
| --- | --- |
| Patient overlap between train and test | Needs the split manifest, which is not in the repository |
| Focal Loss behavior | The training code is in the Colab notebook and PR #46, not in `src/` |
| Speed on the demo machine | Measured on an M4 Pro; the demo machine is not confirmed |
