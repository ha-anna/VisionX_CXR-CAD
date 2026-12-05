# Capstone requirements check (Issue #65)

> Status as of December 4, kept as a record. For the current status and what changed since, see the [requirements checklist](requirements-checklist.md#progress-since-the-december-4-audit).

I compared the official capstone requirements with what we have: the repo (main branch), the Model Performance Report, and the project board (checked 2026-12-04). Each requirement has one status:

- **Complete**: done and we can show it
- **Partial**: some of it is done
- **Missing**: not done
- **Needs verification**: it may exist (slides, Colab, other PRs) but I could not find proof in the repo

The Who column is only my suggestion. The lead should confirm it. Mentor feedback on our latest changes has not come yet.

## Summary (30 items)

- Complete: 6
- Partial: 10
- Needs verification: 8
- Missing: 5
- Waiting for mentor: 1

Most important to do first:
1. Write at least 3 pytest tests and run them in CI (E1)
2. Add the results and Docker commands to the README (E2, D5)
3. Measure how fast /predict is (D3)
4. Build DICOM upload (A2)
5. Fix the slides: the quality filter removed 5 images, not 0 (A5)

## A. Data and preprocessing

| # | Requirement | Status | What I found | What to do | Who | Issue |
|---|---|---|---|---|---|---|
| A1 | NIH ChestX-ray14, 14 labels, "No Finding" separate | Partial | The 14 labels are in `models/best/config.json`. There is no data loading code on main. | Merge or link the data code. | TBD | #46 |
| A2 | DICOM parsing | Missing | `pydicom` is installed, but no code uses it. The API only takes PNG and JPEG. Issue #74 is written, not started. | Build #74. | ha-anna | #74, #60 |
| A3 | CLAHE preprocessing | Partial | Settings are in the config and used in `inference.py`. | Link the preprocessing doc. | TBD | #45 |
| A4 | CLAHE before/after pictures | Needs verification | The pictures are only on the slides. | Put the pictures in `docs/` with a short explanation. | TBD | #45 |
| A5 | Quality filter counts | Needs verification | Report: 5 images removed, 112,115 left, 30,805 patients. Slides say 0, so the slides are wrong. No log in the repo. | Fix the slides. Save the list of the 5 images. | TBD | #26 |
| A6 | Patient-wise split, no overlap | Partial | Report: no patient is shared between train and test or between folds. The check is in the notebook, not in the repo. | Add the check as a script or a test. | TBD | #59 |
| A7 | 85/15 split and 5 folds | Needs verification | Described in the slides. The code is in PR #46, not merged. | Merge #46. | TBD | #46 |

## B. Model and training

| # | Requirement | Status | What I found | What to do | Who | Issue |
|---|---|---|---|---|---|---|
| B1 | DenseNet-121 baseline | Partial | `models/best` is DenseNet-121. Training code is not on main. | Merge the training scripts. | TBD | #46 |
| B2 | EfficientNet-B0 and ensemble | Partial | Ensemble code is in `inference.py`. The 10-model bundle is on Hugging Face. Training code is not on main. | Write down what is in the bundle. | TBD | #46, #76 |
| B3 | Focal loss and gamma 0/1/2 comparison | Needs verification | The report only says gamma 0 was best. No comparison table found. | Find the table and add it to the report. | TBD | #67 |
| B4 | Test-time augmentation | Partial | Flip TTA is in the code. | Say in the report whether it helped. | TBD | #67 |
| B5 | Calibration (temperature scaling, ECE) | Complete | Report: mean ECE went from 0.0854 to 0.0428. | Link the report in the README. | TBD | #67 |
| B6 | Thresholds / operating points | Partial | Report: one Youden cutoff per disease, saved in the model bundle. The 90% sensitivity and 90% specificity points are computed but not used. | Add those two tables to the report. | TBD | #67 |

## C. Evaluation

| # | Requirement | Status | What I found | What to do | Who | Issue |
|---|---|---|---|---|---|---|
| C1 | AUROC and AUPRC per disease | Complete | Report: ensemble mean AUROC 0.8478, AUPRC 0.2767. The table for the other models is still a TODO. The source CSVs are on Google Drive. | Commit the report. Fill the TODOs. | TBD | #67 |
| C2 | Subgroup analysis | Complete | Report: age, sex and view gaps are all under 0.10. | Put a short version in the README. | TBD | #67 |
| C3 | External check (CheXpert) | Partial | Only 202 images and 7 diseases. Mean AUROC 0.8536 vs 0.8589 on NIH. | Say clearly that the sample is small. | TBD | #67 |
| C4 | Error analysis (5 false positives, 5 false negatives, 5 heatmaps outside the lungs) | Needs verification | Report has one example. Issue #33 is Done, but I found no 5/5/5 cases in the repo. The lead said to use what we already have. | Link the #33 output. Note the gap if it is not there. | TBD | #33 |

## D. System

| # | Requirement | Status | What I found | What to do | Who | Issue |
|---|---|---|---|---|---|---|
| D1 | API with /health and /predict | Complete | `src/api/main.py` has both, plus /gradcam and /uptime. | Test it on the live link. | TBD | #41 |
| D2 | Grad-CAM | Complete | The /gradcam endpoint exists. | None. | - | - |
| D3 | /predict in 500 ms or less | Missing | Never measured. | Measure it on the live server and write the number down. | TBD | #34 |
| D4 | Dashboard | Complete | The Streamlit dashboard calls the API. | Test it on the live link. | TBD | - |
| D5 | Dockerfile and docker run commands | Partial | Dockerfiles, `compose.yaml` and `deploy/` exist. The README has no API build/run commands. | Add them to the README. | Madina1727 | #62 |
| D6 | Live demo | Needs verification | New link: https://visionx-viewer.onrender.com/ . I could not open it. | Open it and test /health, /predict and the dashboard. | TBD | #83 |
| D7 | Model file check (SHA-256) | Needs verification | Hashes are in the deployment docs. No comparison shown. | Compare the Hugging Face hash with the server's hash. | TBD | - |

## E. Tests and documents

| # | Requirement | Status | What I found | What to do | Who | Issue |
|---|---|---|---|---|---|---|
| E1 | At least 3 pytest tests | Missing | `tests/` only has a README. CI checks style only. | Write 3 or more tests. Add pytest to CI. | Madina1727 | #59 |
| E2 | README with results | Missing | README has setup and structure but no results. | Add results after C1 to C4 are done. | TBD | #62, #67 |
| E3 | Each member's contribution | Missing | Not in the README. | Everyone writes 3 to 5 lines. | All | new |
| E4 | Model Performance Report | Partial | The report exists. TODOs left: dashboard model version, baseline table. No confidence intervals. | Finish the TODOs. | TBD | #67 |
| E5 | Final presentation | Needs verification | Slides exist but need the quality filter fix (0 to 5). | Update slides after results are final. | likamuradovna | - |
| E6 | Mentor feedback | Waiting | Not received yet. | Add new rows when it arrives. | Lead | - |

## The four items I was asked to check

1. **DICOM parsing:** Missing. Issue #74 will build it.
2. **CLAHE before/after:** Partial. The method is in the code, the pictures are only on the slides.
3. **Quality filter counts:** The report says 5 removed. The slides say 0, so the slides need fixing.
4. **Patient overlap check:** Partial. The report says no overlap, but the check is not in the repo.

## Limits of this check

- I only looked at the main branch. PR #46, Colab and the report may change some statuses.
- I did not test the live demo.
