# Capstone Requirements Audit (Issue #65)

Source of requirements: official capstone page "36_흉부 X-ray 다중 질환 탐지 시스템 (CXR-CAD) 개발" (Notion) + mentor feedback.
Evidence checked: `main` branch of visionx_cxr-cad (read-only), the Model Performance Report (PDF, 2026-12-04), and the project board as of 2026-12-04. Mentor feedback on the latest changes has NOT arrived yet; add rows when it does.
Status: **Complete** / **Partial** / **Missing** / **Needs verification** (evidence may exist in Colab, slides, report or unmerged PRs, but not on `main`).
Priority, Owner and Issue columns are PROPOSALS. Confirm with the lead.

## A. Data and preprocessing

| # | Requirement | Status | Evidence (what I found) | Next action | Priority | Owner | Issue |
|---|---|---|---|---|---|---|---|
| A1 | NIH ChestX-ray14 used, 14 labels, "No Finding" handled separately | Partial | `models/best/config.json` lists 14 labels. No data-loading code on `main` (`src/data/` is empty). | Merge data code or document where it lives. Link the label list in the report. | High | TBD | #46 |
| A2 | DICOM parsing | **Missing** (planned) | `pydicom` is in `requirements.txt`, but no code uses it. The API accepts PNG/JPEG only. Issue #74 (Add DICOM upload) is written and self-assigned by ha-anna; not started. | Build #74 (validation, decoding, no patient metadata shown, KR/EN errors, Grad-CAM + PDF check). | High | ha-anna | #74, #60 |
| A3 | CLAHE preprocessing (clip 2.0, 8x8) | Partial | Parameters are in `config.json` and applied in `inference.py`. | Keep. Link the preprocessing doc. | Medium | TBD | #45 |
| A4 | CLAHE before/after examples (incl. Nodule visibility) | Needs verification | Images exist on the presentation slides, not in the repo. | Add before/after images + short explanation to `docs/` and link from README. | Medium | TBD | #45 |
| A5 | Quality filter with counts | Needs verification | Decided with lead: use the report (5 removed, 112,115 left, 30,805 patients). Slides must be corrected from 0 to 5. No log in the repo. | Fix the slides (0 to 5). Save the list of the 5 removed images (CSV) in the repo. | High | TBD | #26 (done), new |
| A6 | Patient-wise split, no patient overlap | Partial | Report: no patient shared between train/test or between folds (train 26,184 / test 4,621 patients). Check lives in the notebook, not on `main`. | Add an overlap check script and a pytest that fails if any patient appears in two splits. | High | TBD | #59, #46 |
| A7 | Fixed 85/15 test split + GroupKFold on train | Needs verification | Described in the slides (fold 0). Code is in PR #46, not merged. | Merge #46 or link the code. | High | TBD | #46 |

## B. Model and training

| # | Requirement | Status | Evidence | Next action | Priority | Owner | Issue |
|---|---|---|---|---|---|---|---|
| B1 | DenseNet-121 baseline | Partial | `models/best` is a DenseNet-121 (v1.0.0-densenet121-g1). Training script not on `main`. | Merge training scripts. | High | TBD | #46 |
| B2 | EfficientNet-B0 + ensemble | Partial | Ensemble loading and prediction code is in `inference.py`. Deployed bundle `2026_11_23_ensemble` is on Hugging Face. Training code not on `main`. | Document bundle contents (which models, which folds). | High | TBD | #46, #76 |
| B3 | Focal loss / pos_weight, gamma comparison (0/1/2) | Needs verification | No results table in README. | Put the gamma comparison table in the report and README. | Medium | TBD | #67 |
| B4 | Test-time augmentation | Partial | Horizontal-flip TTA is in `predict_ensemble_raw` (`use_tta` flag). | Report whether TTA helped. | Low | TBD | #67 |
| B5 | Probability calibration (temperature scaling, ECE) | Complete (in report) | Temperatures in `calibrate_ensemble_scores`. Report: mean ECE 0.0854 to 0.0428 (MCE did not improve). | Link the report in README. | Medium | TBD | #67 |
| B6 | Operating points / thresholds (Youden, Spec@Sens90, Sens@Spec90) | Partial | Report: Youden J cutoff per finding (in the bundle's `inference_config.json`). Sens90/Spec90 computed in notebook but not used. `models/best/config.json` still has `null`. Bar colors 0.3/0.5 are display only. | Put the Sens90/Spec90 tables in the report. | Medium | TBD | #67 |

## C. Evaluation

| # | Requirement | Status | Evidence | Next action | Priority | Owner | Issue |
|---|---|---|---|---|---|---|---|
| C1 | Per-disease AUROC / AUPRC on the test set | Complete (in report) | Report 2.2: ensemble mean AUROC 0.8478, AUPRC 0.2767. Per-finding table for baseline/best single is a TODO. Source CSVs are on Google Drive. | Commit the report + CSVs (or README summary). Fill the TODOs. | High | TBD | #67, #62 |
| C2 | Subgroup analysis (e.g. sex, age, view) | Complete (in report) | Report section 7: age, sex, view gaps all under 0.10. | Put in README. | Low | TBD | #67 |
| C3 | External validation (CheXpert) | Partial | Report: 202 images, 7 findings, mean AUROC 0.8536 vs 0.8589 on NIH. Too small for per-finding claims. | State the limit clearly. | Low | TBD | #67 |
| C4 | Error analysis: at least 5 false positives, 5 false negatives, 5 cases where the heatmap lands outside the lungs | Needs verification | Decided with lead: use what exists. Report has one worked example; #33 (failure cases) is Done. Nothing in the repo shows the 5/5/5 cases. | Link #33's output in the audit. If it lacks the 5/5/5 cases, mention it as a known gap. | High | TBD | #33 |

## D. System (API, dashboard, deployment)

| # | Requirement | Status | Evidence | Next action | Priority | Owner | Issue |
|---|---|---|---|---|---|---|---|
| D1 | FastAPI with /health, /predict | Complete | `src/api/main.py`: `/health`, `/predict`, `/docs`, plus `/uptime`. Upload validation with 400/413/415. | Verify on the deployed URL. | Low | TBD | #41 (merged) |
| D2 | Grad-CAM explanation | Complete | `/gradcam` endpoint and `grad_cam_overlay` in `inference.py`. | None. | Low | TBD | - |
| D3 | Prediction latency 500 ms or less | **Missing** (not measured) | No timing results anywhere. Grad-CAM and ensemble may be slow. | Measure /predict on the deployed server and write down the number. | High | TBD | #34 |
| D4 | Dashboard | Complete | Streamlit dashboard in `src/dashboard/` calls the API over HTTP. | Verify on the deployed URL. | Low | TBD | - |
| D5 | Dockerfile + docker run instructions | Partial | `Dockerfile`, `Dockerfile.streamlit`, `compose.yaml`, `deploy/` exist. README lacks the API build/run commands. | Add the exact `docker build` and `docker run` commands to README. | Medium | Madina1727 | #62 |
| D6 | Deployed demo | Needs verification | New URL from the lead: https://visionx-viewer.onrender.com/ . I could not open it from my side. Deploy issues #47, #78 are Done; #83 (custom domain, HTTPS) is Ready. | Open the live URL and confirm /health, /predict, dashboard. | High | TBD | - |
| D7 | Model file integrity (SHA-256) | Needs verification | Hashes are mentioned in the deployment docs. No comparison shown. | Compare the Hugging Face file hash with the one the server uses. | Medium | TBD | - |

## E. Software quality and documentation

| # | Requirement | Status | Evidence | Next action | Priority | Owner | Issue |
|---|---|---|---|---|---|---|---|
| E1 | At least 3 pytest tests | **Missing** | `tests/` has only a README. CI runs lint and format checks only, not pytest. | Write 3+ tests (patient overlap, preprocessing shape, API /health). Add a pytest step to CI. | High | Madina1727 | #59 |
| E2 | README with results (AUROC/AUPRC/ECE, operating point, subgroup, external validation, error cases) | **Missing** | README has structure, make commands, setup, team, deployment pointer. No results. | Fill in after C1-C4 are done. | High | TBD | #62, #67 |
| E3 | Individual contribution summaries | **Missing** | Not in README. | Each member writes 3-5 lines. | Medium | All | new |
| E4 | Final report / performance report | Partial | Model Performance Report exists (issue #67, still Ready on board). It has TODOs: dashboard model version, baseline per-finding table, no confidence intervals. | Confirm the format and deadline with the lead. | High | TBD | #67 |
| E5 | Final presentation | Needs verification | Slides exist. | Update after results are final. | Medium | likamuradovna | - |
| E6 | Mentor feedback on latest changes | Waiting | Not received yet. | Check back; add new rows. | High | Lead | - |

## Four items you asked me to verify explicitly

1. **DICOM parsing**: Missing. Only the library is installed, nothing uses it. Issue #74 (Ready, unassigned) covers it.
2. **CLAHE before/after**: Partial. Method is in config and code, example images exist only on slides. Issue #45 (Backlog) covers the doc.
3. **Quality-filter counts**: Needs verification. Report says 5 removed, slides say 0. No file in the repo.
4. **Patient-split overlap**: Partial. Report confirms no overlap. The check is in the notebook, not a repo script or test. Issue #59 covers tests.

## Notes and limits

- I only read `main`. Anything in PR #46, Colab, or the report may change a status from Missing or Needs verification to Complete.
- I did not test the live demo.
- Owners are blank on purpose. Please agree on them with the lead.
