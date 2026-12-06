# Requirements checklist

This page maps each requirement of the project brief (36_흉부 X-ray 다중 질환 탐지 시스템) to where it is met. Results are summarised in the [README](../README.md#results), and the full tables are in the [model evaluation results](model-evaluation-results.md).

This page builds on Malika's [requirements audit](requirements-audit.md) of December 4. Its item IDs (A1–E6) are listed under each section heading, and [Progress since the December 4 audit](#progress-since-the-december-4-audit) shows what changed for each item and what is left.

Status:

- **Met:** done, and the evidence is in the repository or the README.
- **Results pending:** the code exists; the numbers or figures still have to be produced by the evaluation run and added to the README.
- **Partial:** done in part; the note says what is missing.

## 1. Data preprocessing

Audit items: A1–A7

| Requirement | Status | Where |
| --- | --- | --- |
| Load NIH ChestX-ray14 (112,120 images) | Met | [`src/data/dataset.py`](../src/data/dataset.py) `build_metadata` |
| Parse DICOM metadata and pixels with pydicom; remove PHI, never store it | Met | [`src/api/dicom.py`](../src/api/dicom.py); [sample](../samples/README.md) with fake patient details |
| Multi-hot encoding of 14 findings; "No Finding" handled separately | Met | [`src/data/labels.py`](../src/data/labels.py), [`tests/data/test_labels.py`](../tests/data/test_labels.py) |
| Resize to 224 × 224 and ImageNet normalisation | Met | [`src/models/inference.py`](../src/models/inference.py), [`src/models/architectures.py`](../src/models/architectures.py), [golden test](../tests/models/test_preprocessing.py) |
| CLAHE, with a before/after visibility analysis | Met | [CLAHE visibility](model-evaluation-results.md#clahe-visibility); code: `clahe_visibility_analysis` in [`src/data/dataset.py`](../src/data/dataset.py) |
| Filter images that are too bright or too dark, and record the count | Met | `apply_quality_filter` in [`src/data/dataset.py`](../src/data/dataset.py); [`quality_filter_report.txt`](results/quality_filter_report.txt): 5 of 112,120 removed, all for low contrast |
| Patient-wise 85:15 train/test split; 5-fold GroupKFold inside train; test evaluated once | Met | `make_splits` in [`src/data/dataset.py`](../src/data/dataset.py) |
| Verify and document that no patient is in two sets | Met | [`leakage_check.txt`](results/leakage_check.txt): no overlap between train and test, or within any fold; `leakage_check` in [`src/data/dataset.py`](../src/data/dataset.py) stops the run on overlap |
| Prevalence table | Met | [Prevalence and class weights](model-evaluation-results.md#prevalence-and-class-weights) |
| Co-occurrence heatmap | Met | [Co-occurrence](model-evaluation-results.md#co-occurrence) |

## 2. Model training

Audit items: B1, B3

| Requirement | Status | Where |
| --- | --- | --- |
| DenseNet-121 (ImageNet) baseline with 14 sigmoid outputs | Met | [`src/models/architectures.py`](../src/models/architectures.py) |
| Focal loss written by hand | Met | [`src/models/losses.py`](../src/models/losses.py) |
| γ = 0, 1, 2 experiment as a table, with the reason for the choice | Met | [Focal loss γ experiment](model-evaluation-results.md#focal-loss-γ-experiment) |
| pos_weight from prevalence | Met | `compute_pos_weight` in [`src/models/losses.py`](../src/models/losses.py) |
| AdamW and cosine annealing | Met | [`src/models/train.py`](../src/models/train.py) |
| 5-fold patient-wise cross-validation | Met | `run_cv` in [`src/models/train.py`](../src/models/train.py) |
| Early stopping (patience 5, validation AUROC) | Met | `train_fold` in [`src/models/train.py`](../src/models/train.py), [`src/config.py`](../src/config.py) |
| Fold results with mean ± std | Met | [Cross-validation](model-evaluation-results.md#cross-validation): DenseNet-121 0.8322 ± 0.0031, EfficientNet-B0 0.8274 ± 0.0027 |

## 3. TTA and ensemble

Audit items: B2, B4

| Requirement | Status | Where |
| --- | --- | --- |
| Horizontal-flip TTA at inference | Met | [`src/models/inference.py`](../src/models/inference.py) |
| Document the TTA limitation for left/right findings in Grad-CAM | Met | [README](../README.md#grad-cam-and-error-analysis): heatmaps use the original image only |
| Mean AUROC with and without TTA | Met | [Model comparison](model-evaluation-results.md#model-comparison): +0.0003 for the ensemble, about +0.003 for single checkpoints |
| EfficientNet-B0 trained in addition | Met | [`src/models/architectures.py`](../src/models/architectures.py); 5 folds in the deployed bundle |
| Soft-voting ensemble | Met | [`src/models/inference.py`](../src/models/inference.py) |
| Gain over a single model | Met | [README](../README.md#model-comparison): 0.8330 → 0.8478 |

## 4. Evaluation

Audit items: B5, B6, C1–C3

| Requirement | Status | Where |
| --- | --- | --- |
| AUROC and AUPRC per finding (14 each) | Met | [Ensemble results per finding](model-evaluation-results.md#ensemble-results-per-finding) |
| Mean AUROC ≥ 0.80 | Met | 0.8478 ([README](../README.md#targets)) |
| Youden's J cutoff per finding | Met | In the model bundle; applied by the API and shown in the viewer |
| Specificity at 90% sensitivity; sensitivity at 90% specificity | Met | [Operating points](model-evaluation-results.md#operating-points-for-screening-and-confirmation) |
| Operating point for screening vs confirmation | Met | [Operating points](model-evaluation-results.md#operating-points-for-screening-and-confirmation), [README](../README.md#operating-points) |
| Reliability diagram | Met | [Calibration](model-evaluation-results.md#calibration) |
| ECE ≤ 0.10, temperature scaling compared before and after | Met | 0.0854 → 0.0428 ([README](../README.md#calibration)) |
| Mean AUROC by sex, age (0–40, 40–60, 60+) and view (PA/AP) | Met | [Subgroups](model-evaluation-results.md#subgroups), over all available and over the 13 shared findings |
| Cause analysis for subgroup gaps ≥ 0.10 AUROC | Met | No mean gap reaches 0.10; the four single-finding gaps of 10% or more are analysed in [Findings with a gap of 10% or more](model-evaluation-results.md#findings-with-a-gap-of-10-or-more) |
| External dataset (CheXpert or PadChest) | Met | [`src/evaluation/external.py`](../src/evaluation/external.py); 202 CheXpert images |
| Internal vs external drop | Met | 0.8589 → 0.8536 on 7 findings ([README](../README.md#external-validation-and-domain-shift)) |
| At least 3 causes of domain shift | Met | [README](../README.md#external-validation-and-domain-shift) |

## 5. Explainability and error analysis

Audit items: C4, D2

| Requirement | Status | Where |
| --- | --- | --- |
| Grad-CAM on the last convolution layer | Met | [`src/models/inference.py`](../src/models/inference.py) |
| Heatmaps for positive findings | Met | Viewer: heatmap for any selected finding; the Top-1 heatmap loads first |
| Overlay on the original image | Met | Viewer and PDF report |
| At least 5 cases with activation outside the lungs | Partial | 19 of 100 in the [first run](model-evaluation-results.md#activation-outside-the-lungs) (single fold); re-run with the API's five-fold heatmap pending ([notebook](../notebooks/2026-12-06_gradcam_rerun.ipynb)) |
| Shortcut learning (bone, device, text) | Partial | One possible device shortcut found among the [error cases](model-evaluation-results.md#patterns-and-improvements); categories for the outside-the-lungs cases pending (`outside_lung_analysis` in [`src/xai/gradcam.py`](../src/xai/gradcam.py)) |
| At least 5 false positives with Grad-CAM | Met | 6 cases with heatmaps and readings in [Error cases](model-evaluation-results.md#error-cases) |
| At least 5 false negatives with Grad-CAM | Met | 6 cases, same section |
| Model error vs label error; common patterns and improvements | Met | [Patterns and improvements](model-evaluation-results.md#patterns-and-improvements); readings are not a radiologist's |

## 6. Serving API

Audit items: D1, D3, D7

| Requirement | Status | Where |
| --- | --- | --- |
| FastAPI server | Met | [`src/api/main.py`](../src/api/main.py) |
| `GET /health` with server and model status | Met | [Endpoints](api/endpoints.md) |
| `POST /predict` with a PNG/JPEG upload | Met | Also accepts DICOM |
| 14 probabilities, detected findings, Top-1 Grad-CAM as Base64 | Met | [`src/api/schemas.py`](../src/api/schemas.py) |
| Pydantic schemas | Met | [`src/api/schemas.py`](../src/api/schemas.py), [contract tests](../tests/api/test_contract.py) |
| ≤ 500 ms per image | Met | Scores: 353 ms server median ([benchmark](performance/2026-12-05_03-03-33_43cb2c5.md)); with the Top-1 heatmap: 658 ms |
| Swagger UI at `/docs` | Met | [Live](https://api.visionx.haanna.com/docs) |
| Error message for invalid formats | Met | [`tests/api/test_errors.py`](../tests/api/test_errors.py) |

## 7. Dashboard

Audit items: D4, D6

| Requirement | Status | Where |
| --- | --- | --- |
| Streamlit | Met | [`src/dashboard/`](../src/dashboard/) |
| PNG and JPEG upload | Met | Also DICOM |
| Original image with Grad-CAM overlay | Met | Original, Grad-CAM and split views |
| Horizontal bars for the 14 probabilities | Met | Findings list |
| Colours: red ≥ 0.5, yellow 0.3–0.5, green < 0.3 | Met | [`viewer.js`](../src/dashboard/components/viewer/viewer.js) |
| Detected findings highlighted | Met | Flagged findings panel |
| No model loaded in the dashboard; HTTP to the API only | Met | [`src/dashboard/services/api_client.py`](../src/dashboard/services/api_client.py); the dashboard image has no PyTorch |

## 8. Environment and deliverables

Audit items: D5, E1–E4

| Requirement | Status | Where |
| --- | --- | --- |
| Dockerfile for the API | Met | [`Dockerfile`](../Dockerfile) |
| Runs with `docker build` and `docker run` | Met | [README](../README.md#run-with-docker); needs the team's Hugging Face token for the model |
| At least 3 pytest tests: preprocessing, multi-hot encoding, API schema | Met | [`tests/`](../tests/); run in CI on every pull request |
| README: run commands | Met | [Run with Docker](../README.md#run-with-docker) |
| README: performance table (AUROC, AUPRC, ECE) | Met | [Targets](../README.md#targets), [Model comparison](../README.md#model-comparison) |
| README: γ results | Met | [Training and focal loss](../README.md#training-and-focal-loss) |
| README: operating points | Met | [Operating points](../README.md#operating-points) |
| README: subgroups and causes | Met | [Subgroups](../README.md#subgroups) |
| README: external validation and domain shift | Met | [External validation](../README.md#external-validation-and-domain-shift) |
| README: FP/FN Grad-CAM report | Met | [Grad-CAM and error analysis](../README.md#grad-cam-and-error-analysis) |
| README: each member's contribution | Partial | [Team](../README.md#members-and-contributions); each member confirms their line |

## Constraints

| Constraint | Status | Where |
| --- | --- | --- |
| NIH ChestX-ray14 as the main dataset; metrics stated as "against NIH labels" | Met | [README](../README.md) notice |
| Test labels never used for training | Met | Cutoffs and temperatures are fitted on out-of-fold predictions |
| Settings in environment variables or config files | Met | [`.env.example`](../.env.example), [`src/config.py`](../src/config.py), [`src/api/config.py`](../src/api/config.py) |
| Issues and pull requests used for development history | Met | [GitHub workflow](github-workflow/README.md) |
| Educational use only; final diagnosis by a professional | Met | README notice, viewer and PDF report |

## Progress since the December 4 audit

| # | Dec 4 | Dec 6 | What changed | Next step |
|---|---|---|---|---|
| A1 | Partial | Met | Data loading code merged in `src/data/dataset.py` (#46) | - |
| A2 | Missing | Met | DICOM upload with PHI removal (#89), safety checks (#119) | - |
| A3 | Partial | Met | CLAHE in the training code (#46) and the API | - |
| A4 | Needs verification | Met | CLAHE before/after table from the evaluation exports | - |
| A5 | Needs verification | Met | 5 removed images stated in the README | Check that the slides say 5, not 0 |
| A6 | Partial | Met | `leakage_check.txt` from the reported split is in `docs/results/` | - |
| A7 | Needs verification | Met | `make_splits` merged (#46) | - |
| B1 | Partial | Met | Training code merged (#46) | - |
| B2 | Partial | Met | Training code merged (#46); bundle described in the [model management guide](api/model-management.md) | - |
| B3 | Needs verification | Met | γ table with the reasons for γ = 0 | - |
| B4 | Partial | Met | AUROC with and without TTA for every model; heatmap limitation documented | - |
| B5 | Complete | Met | Linked from the README | - |
| B6 | Partial | Met | Sens 90% and Spec 90% operating points with NPV, and the screening vs confirmation reasoning | - |
| C1 | Complete | Met | AUROC and AUPRC for each finding in the evaluation results | - |
| C2 | Complete | Met | Subgroup tables over shared findings; single-finding gaps of 10% or more analysed | Confidence intervals per subgroup (optional) |
| C3 | Partial | Met | Small sample stated in the README; 4 domain-shift causes | Larger CheXpert run if possible (#138) |
| C4 | Needs verification | Partial | 6 FP and 6 FN cases reviewed on their Grad-CAM, with readings and improvements | Outside-the-lungs re-run with the five-fold heatmap, and shortcut categories (#139) |
| D1 | Complete | Met | - | - |
| D2 | Complete | Met | Heatmap averaged over five DenseNet folds (#117) | - |
| D3 | Missing | Met | 353 ms server median for scores ([benchmark](performance/2026-12-05_03-03-33_43cb2c5.md), #106) | - |
| D4 | Complete | Met | Redesigned viewer (#77) | - |
| D5 | Partial | Met | `docker build` and `docker run` steps in the README (#140) | Try the steps once on a clean machine |
| D6 | Needs verification | Met | Live dashboard and API linked in the README | - |
| D7 | Needs verification | Met | The build checks the archive's SHA-256, and each deploy checks the model's scores (#119) | - |
| E1 | Missing | Met | API, dashboard, model and label tests; pytest and mypy in CI (#88, #108) | - |
| E2 | Missing | Partial | Results section in the README (#140) | Fill in the pending results |
| E3 | Missing | Partial | Contribution table in the README (#140) | Each member confirms their line |
| E4 | Partial | Partial | - | Update the report with the final numbers (#140) |
| E5 | Needs verification | Open | - | Update the slides after the results are final |
| E6 | Waiting | Met | Mentor feedback received on December 5; addressed in #117 and #119 | - |

**December 6 totals:** Met 25, Partial 4, Open 1.

When an item is resolved, update both its row above and the matching requirement in this checklist.

## Bonus tasks (optional)

Not attempted: Monte Carlo dropout uncertainty, Vision Transformer, out-of-distribution detection.
