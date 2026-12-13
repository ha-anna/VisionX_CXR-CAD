[English](evaluation-pipeline.md) | [한국어](evaluation-pipeline.ko.md)

# Evaluation Pipeline: Research and Recommendation

**VisionX CXR-CAD research note for Issue #66**

Goal: define a repeatable way to evaluate a new VisionX model or ensemble and compare it with the deployed ensemble.

## Recommendation

1. **Treat every model as a bundle**, in the same format the API already loads: `inference_config.json` plus a `models/` directory of checkpoints (see `load_ensemble_models` in `src/models/inference.py`). The deployed ensemble is the bundle in `MODEL_BUNDLE_DIR`. A candidate is just another bundle, so one evaluator can score both.
2. **Run the first version as one command on a GPU Colab runtime**: `python scripts/evaluate.py --config configs/eval.yaml`. The Colab notebook only clones the repo and calls this command. Smoke-test the command locally in the Dev Container on a small subset (`--limit`).
3. **Do not use GitHub Actions in the first version.** There is no CI in the repository yet, standard runners have no GPU, and the test data and checkpoints are too large and must not be uploaded to a runner.
4. **Keep the logic in `src/evaluation/`** and keep `scripts/evaluate.py` short, as `scripts/README.md` asks.

Why Colab: the checkpoints and the patient-level split are stored on Google Drive, the notebook already downloads the NIH images from Kaggle, a GPU turns the run into minutes, and no new infrastructure is needed.

## What exists today

| Where | What | Reuse |
| --- | --- | --- |
| Colab notebook `cxr_cad_colab` (kept outside Git; outputs contain X-ray images) | Training and evaluation in one notebook. `evaluate.run_full_evaluation` computes per-class AUROC/AUPRC, thresholds from out-of-fold predictions, calibration, and subgroups. | Metric functions (AUROC, AUPRC, sensitivity/specificity/PPV/NPV, Youden threshold), the patient-wise split, the patient-overlap check |
| `src/models/inference.py` | `load_ensemble_models`, `preprocess_tensor`, `calibrate_ensemble_scores` | Loading a bundle and preprocessing exactly as the API does |
| `src/api/main.py` | Reads `thresholds_calibrated[label]["Youden J"]` from `inference_config.json` | Same threshold rule for evaluation as in serving |
| `src/evaluation/`, `scripts/`, `tests/` | Empty (README only) | Home for the implementation |

### Manual steps in the notebook

- Paths (`NIH_ROOT`, `WORK_DIR`) are edited by hand in cells, and cells must run in order.
- Colab-specific setup is inline (`drive.mount`, `!pip`, Kaggle download).
- Source modules are written into the notebook with `%%writefile`, so a second copy of the code exists next to `src/`.
- Evaluation only handles models trained in the same notebook (checkpoint names `{arch}_g{gamma}_f{fold}.pth`, all folds averaged). It cannot score an arbitrary model or compare two models.
- Some report columns are filled in manually (`interpretation`, `gradcam_analysis`, `manual_category`).

### Gaps to close

1. **No candidate vs deployed comparison.** This is the core of this task.
2. **Preprocessing must match serving.** The notebook scores a cached 224×224 CLAHE array, while the API preprocesses each uploaded image with `preprocess_tensor` using the bundle's settings. The evaluator should read the preprocessing from the bundle config and the first run must confirm the cache matches it (in particular `applied_before_resize`).
3. **`predict_ensemble_raw` works on one image at a time.** About 17k test images need a batched version that reuses `preprocess_tensor` and the loaded models.
4. **Cached predictions are named only by model**, so stale results can be reused after the split or preprocessing changes. The first version writes its prediction files explicitly and does not reuse hidden caches.

## Inputs required to reproduce a run

All inputs go into one config file (`configs/eval.yaml`). The run records them in `run_manifest.json`.

| Input | Source | Notes |
| --- | --- | --- |
| Model version | Bundle directory for the candidate and for the deployed ensemble | Record the SHA-256 of `inference_config.json` and every checkpoint. For the deployed bundle also record the archive name and Hugging Face revision from `docs/deployment.md`. |
| Inference settings | Read from the bundle: `preprocessing`, `use_tta`, `archs`, `temperatures` | Not overridable in the first version, so evaluation matches serving. Batch size and device may be set freely. |
| Patient-level split | Split manifest CSV: `image`, `patient_id`, `split`, and the 14 label columns | The notebook's `make_splits` created it once (seed 42, 85/15 `GroupShuffleSplit` by patient). Evaluate only `split == "test"`. Record its SHA-256. Keep it out of Git (dataset metadata) and share it through team storage. |
| Threshold configuration | `thresholds_calibrated` in each bundle's `inference_config.json`, criterion `Youden J` | Thresholds must be fitted on out-of-fold validation predictions, never on the test set. A candidate bundle without thresholds gets threshold-free metrics only. |
| Images | NIH ChestX-ray14 image folder | Path set in the config. |

## Execution options

Test set: about 17k images (15% of about 112k). Running 10 checkpoints with and without flip-TTA is about 340k forward passes. The bundle is roughly 220 MB (estimate: five DenseNet-121 checkpoints at 28 MB each, as in `models/best`, plus five smaller EfficientNet-B0 checkpoints). Measure the real runtime on the first run and record it here.

| | Local command (Dev Container) | GitHub Actions (manual) | GPU notebook (Colab) |
| --- | --- | --- | --- |
| Hardware | CPU only in the container | Standard runners, no GPU | GPU (T4/L4/A100 depending on plan) |
| Runtime | Likely hours for the full test set; fine for a small subset | Same CPU limits, plus job time limits | Minutes (estimate) |
| Artifact storage | Local folder (outputs are ignored by Git) | Workflow artifacts, limited size and retention | Google Drive |
| Data and weights | Must be downloaded locally | Must be uploaded to the runner; patient-derived data and weights should not be | Checkpoints and split already on Drive; images downloaded from Kaggle |
| Extra work | None | Create the first workflow in the repo | Thin wrapper notebook |

Render, which hosts the API, is not an option: `docs/deployment.md` notes that even a single prediction can exceed the 512 MB limit.

A later step can add a manually triggered workflow that only recomputes metrics from saved prediction CSVs (CPU only, small files). That requires `--from-predictions` mode in the script.

## First version outputs

All files are written to one output directory per run.

| File | Content |
| --- | --- |
| `run_manifest.json` | Config, SHA-256 of bundles and split manifest, git commit, library versions, date, patient-overlap result |
| `predictions_<name>.csv` | `image`, `patient_id`, and one calibrated score per finding, for each model |
| `metrics_per_finding.csv` | Per model and finding: positives, prevalence, AUROC, AUPRC, and sensitivity, specificity, PPV, NPV at the model's `Youden J` threshold |
| `comparison.csv` | Side-by-side candidate vs deployed ensemble per finding with differences |
| `report.md` | Short summary table with mean metrics |

Labels in NIH ChestX-ray14 are text-mined, so these numbers describe agreement with those labels, not clinical performance.

## Not in the first version

Patient-level bootstrap confidence intervals, subgroup analysis (sex, age, view), calibration error, Grad-CAM, external validation, and a GitHub Actions workflow. Each can be added as a separate issue once the base run works.

## Open questions

- Where will the team keep the split manifest and the NIH images (Drive folder or other storage)?
- Do the deployed bundle's preprocessing settings (`applied_before_resize`) match how the notebook cache was built?
- The output columns should match the table format of the "Model performance report and score guide" issue.

## Implementation

Tracked in the linked implementation issue (75).
