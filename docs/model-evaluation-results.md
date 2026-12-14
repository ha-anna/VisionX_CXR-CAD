[English](model-evaluation-results.md) | [한국어](model-evaluation-results.ko.md)

# Model evaluation results

These tables come from the team's Model Performance Report. The evaluated checkpoint names, horizontal-flip test-time augmentation (TTA), and all 14 displayed Youden's J cutoffs agree with the available configuration for model bundle `2026_11_23_ensemble`. The other tables and the two figures come from the evaluation exports copied to [`results/`](results/).

## Model and split

- **Model version:** bundle `2026_11_23_ensemble`, the one the API serves. It is the archive `visionx-ensemble-2026-11-23.tar.gz` in the Hugging Face repository `visionx-cxr-cad/visionx-ensemble`, revision `385700e7b95439a4cc7bea437224104a68fb82a4` (pinned in the `Dockerfile` and `scripts/download_models.sh`).
- **Model bundle:** five DenseNet-121 checkpoints and five EfficientNet-B0 checkpoints, combined by soft voting with horizontal-flip TTA. All checkpoints use focal loss γ = 0.
- **Training split:** 95,391 images from 26,184 patients. Out-of-fold predictions from five patient-wise folds were used to choose TTA, temperature-scaling parameters, and cutoffs.
- **Held-out NIH ChestX-ray14 test split:** 16,724 images from 4,621 patients. Internal metrics measure agreement with the NIH reference labels.

The quality filter removed five images out of 112,120, all for low contrast (intensity standard deviation below 10); none was too dark, too bright or unreadable ([`quality_filter_report.txt`](results/quality_filter_report.txt)). The thresholds sit far in the tails of the distribution, so the filter only catches images that are nearly blank:

![Mean intensity and intensity standard deviation of all images, with the quality-filter thresholds in red](results/quality_filter_hist.png)

The [leakage check](results/leakage_check.txt) confirms that no patient is in both the training and the test split, and that in each of the five folds no patient is in both the training and the validation part (about 20,947 training and 5,237 validation patients per fold).

## How to read the metrics and scores

All metrics compare the model with the NIH reference labels on the test split. The labels were extracted automatically from radiology reports, so the numbers measure agreement with those labels, not clinical accuracy.

| Metric | What it measures | How to read it |
| --- | --- | --- |
| AUROC | How well the scores rank images: the chance that a random image with the finding scores higher than a random image without it | 0.5 is guessing, 1.0 is perfect ranking. It does not depend on a cutoff or on how common the finding is. |
| AUPRC | Precision averaged over all recall levels (average precision) | Guessing gives the finding's prevalence, for example 0.0026 for Hernia. Compare it with the prevalence, not with 1.0. Rare findings have low AUPRC even when AUROC is high. |
| Sensitivity | Share of images with the finding that are flagged | How many true cases the cutoff catches. |
| Specificity | Share of images without the finding that are not flagged | How many normal cases the cutoff leaves alone. |
| PPV | Share of flagged images that have the finding | How often a flag is right. It falls when the finding is rare. |
| NPV | Share of images below the cutoff that do not have the finding | How safe a "below cutoff" result is. |
| Youden's J | Sensitivity + specificity − 1 | The dashboard cutoff is the score where J is highest on the out-of-fold predictions. |
| ECE | Average gap between the score and the observed share of positive images, over groups of images with similar scores | 0 means a score of 0.3 is right about 30% of the time. The project target was 0.10 or less. |
| MCE | The largest gap in any group | Shows the worst group, often a small one with high scores. |

**Are the scores calibrated?** Yes. The API divides each finding's logit by a temperature fitted on the out-of-fold predictions, and the dashboard shows these calibrated scores ([Calibration](#calibration)). The temperatures were fitted on NIH data and do not transfer to CheXpert ([External validation](#external-validation)).

**How the dashboard decides the status.** Each finding has its own cutoff, from the table in [Dashboard cutoffs](#dashboard-cutoffs).

- **Flagged:** the calibrated score is equal to or higher than the cutoff. Because cutoffs differ, a low score can be flagged: the Hernia cutoff is 0.0013.
- **Below cutoff:** the score is lower than the cutoff. When no finding is flagged, this does not mean the X-ray is normal; the PDF report says so.
- **Not evaluated:** the service returned scores without cutoffs, so nothing can be flagged.

The bar colors only show the score range (green below 0.3, amber 0.3 to 0.5, red 0.5 and above); the black mark on the bar is the cutoff. The [worked example](#worked-example) follows one image from score to status.

## Data preparation

### Prevalence and class weights

Counts are images with each label in the whole dataset after the quality filter (112,115 images); a finding can co-occur with others. The negative-to-positive ratio is measured on the training split. Training used the square root of that ratio as the loss's `pos_weight` (`pos_weight_mode="sqrt"`, capped at 50), which weights rare findings more without letting Hernia's ratio of 517 dominate the loss.

| Finding | Images | Prevalence % | Training images | Negative / positive | pos_weight used |
| --- | --- | --- | --- | --- | --- |
| No Finding | 60,358 | 53.84 | 51,339 | - | - |
| Infiltration | 19,894 | 17.74 | 16,953 | 4.6 | 2.15 |
| Effusion | 13,317 | 11.88 | 11,382 | 7.4 | 2.72 |
| Atelectasis | 11,558 | 10.31 | 9,867 | 8.7 | 2.94 |
| Nodule | 6,331 | 5.65 | 5,401 | 16.7 | 4.08 |
| Mass | 5,782 | 5.16 | 4,947 | 18.3 | 4.28 |
| Pneumothorax | 5,301 | 4.73 | 4,491 | 20.2 | 4.50 |
| Consolidation | 4,667 | 4.16 | 3,975 | 23.0 | 4.80 |
| Pleural_Thickening | 3,385 | 3.02 | 2,888 | 32.0 | 5.66 |
| Cardiomegaly | 2,776 | 2.48 | 2,350 | 39.6 | 6.29 |
| Emphysema | 2,516 | 2.24 | 2,099 | 44.4 | 6.67 |
| Edema | 2,303 | 2.05 | 1,970 | 47.4 | 6.89 |
| Fibrosis | 1,686 | 1.50 | 1,405 | 66.9 | 8.18 |
| Pneumonia | 1,431 | 1.28 | 1,211 | 77.8 | 8.82 |
| Hernia | 227 | 0.20 | 184 | 517.4 | 22.75 |

### Co-occurrence

![Co-occurrence of the 14 findings](results/cooccurrence_heatmap.png)

The diagonal is each finding's image count; other cells count images that carry both findings (colour on a log scale). The most frequent pairs are Effusion with Infiltration (4,000 images), Atelectasis with Effusion (3,275) and Atelectasis with Infiltration (3,264). Because findings often appear together, the model scores each one independently with a sigmoid output rather than choosing a single class with softmax.

### CLAHE visibility

CLAHE (clip limit 2.0, 8 × 8 tiles) was compared before and after on the NIH images that have lesion boxes (`BBox_List_2017.csv`). Visibility is the lesion's contrast-to-noise ratio (CNR) against a ring around its box; a change of more than 5% counts as improved or worse.

| Finding | Boxes | Mean CNR before | Mean CNR after | Improved | Unchanged | Worse |
| --- | --- | --- | --- | --- | --- | --- |
| Effusion | 153 | 0.284 | 0.307 | 51.0% | 6.5% | 42.5% |
| Nodule | 79 | 0.322 | 0.327 | 48.1% | 5.1% | 46.8% |
| Cardiomegaly | 146 | 0.433 | 0.305 | 10.3% | 2.1% | 87.7% |

![Three examples per finding before and after CLAHE, with the NIH lesion box in red](results/clahe_examples.png)

CLAHE did not improve lesion contrast consistently. For effusions and nodules it helped in about half of the cases and made the other half worse, so the mean barely moved. For Cardiomegaly it lowered contrast in 88% of cases: the heart box is large, and CLAHE equalises contrast within each tile, which flattens the difference between the heart and the surrounding lung. CLAHE was kept because the model was trained with it. Its effect on accuracy was tested separately in the [resolution and CLAHE experiment](#resolution-and-clahe-experiment): removing it made no measurable difference.

## Focal loss γ experiment

DenseNet-121 was trained with γ = 0, 1 and 2 on fold 0 (`gamma_folds` in [`src/config.py`](../src/config.py)), with the same class weights, and compared on that fold's validation images. γ = 0 makes the focal loss equal to class-weighted binary cross-entropy.

| γ | Mean AUROC | Mean AUPRC | ECE | Change in AUROC vs γ = 0 | Reading |
| --- | --- | --- | --- | --- | --- |
| **0** | **0.8313** | **0.2669** | **0.084** | - | Best on all three measures; chosen |
| 1 | 0.8307 | 0.2666 | 0.152 | -0.0006 | Ranking unchanged, calibration much worse |
| 2 | 0.8249 | 0.2511 | 0.215 | -0.0064 | Ranking and calibration both worse |

Focal loss multiplies each example's loss by (1 − p)^γ, where p is the probability the model gives the correct label, so confident, easy examples count less and hard ones more. Here it did not help:

- **The imbalance was already handled.** The class weights raise the contribution of rare positives, so there was little left for focal loss to correct.
- **Many "hard" examples are label errors.** NIH labels were mined automatically from reports. Focal loss concentrates on the examples the model disagrees with, and with noisy labels many of those are wrong labels, not difficult images.
- **Calibration suffers.** Down-weighting confident predictions pushes scores toward the middle, so ECE doubles at γ = 1 and nearly triples at γ = 2. VisionX shows scores against cutoffs, so calibration matters.

The comparison uses one fold, so the 0.0006 difference between γ = 0 and γ = 1 is within noise; the drop at γ = 2 and the ECE increases are not.

## Cross-validation

Each architecture was trained five times, each time validating on a different fold of patients, with γ = 0. Validation metrics come from the best epoch, chosen by validation AUROC with early stopping (patience 5). Full results are in [`cv_densenet121_g0.csv`](results/cv_densenet121_g0.csv) and [`cv_efficientnet_b0_g0.csv`](results/cv_efficientnet_b0_g0.csv).

| Fold | DenseNet-121 AUROC | DenseNet-121 AUPRC | DenseNet-121 ECE | EfficientNet-B0 AUROC | EfficientNet-B0 AUPRC | EfficientNet-B0 ECE |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 0.8313 | 0.2669 | 0.084 | 0.8286 | 0.2572 | 0.102 |
| 1 | 0.8359 | 0.2661 | 0.080 | 0.8292 | 0.2514 | 0.094 |
| 2 | 0.8308 | 0.2647 | 0.081 | 0.8285 | 0.2693 | 0.084 |
| 3 | 0.8347 | 0.2685 | 0.080 | 0.8280 | 0.2624 | 0.074 |
| 4 | 0.8282 | 0.2580 | 0.092 | 0.8225 | 0.2544 | 0.074 |
| **Mean ± std** | **0.8322 ± 0.0031** | **0.2648 ± 0.0041** | **0.083 ± 0.005** | **0.8274 ± 0.0027** | **0.2590 ± 0.0071** | **0.086 ± 0.012** |

The folds agree closely (standard deviation about 0.003 AUROC), so no fold is unusually easy or hard. Early stopping picked epochs 3–6 for both architectures; a fold took about 6.6 minutes to train for DenseNet-121 and 3.9 minutes for EfficientNet-B0. DenseNet-121 is slightly stronger, as on the test split. These validation results match the test results of a single checkpoint without TTA (0.8299 and 0.8253), which suggests that the test split behaves like the training data.

## Model comparison

All rows use the same held-out test split. "Single checkpoint" is the mean (± standard deviation) of the five fold checkpoints evaluated one by one; "five checkpoints averaged" combines their predictions.

| Model | TTA | Mean AUROC | Mean AUPRC |
| --- | --- | --- | --- |
| DenseNet-121, single checkpoint | No | 0.8299 ± 0.0038 | 0.2494 ± 0.0031 |
| DenseNet-121, single checkpoint | Yes | 0.8330 ± 0.0039 | 0.2549 ± 0.0047 |
| DenseNet-121, five checkpoints averaged | No | 0.8446 | 0.2702 |
| DenseNet-121, five checkpoints averaged | Yes | 0.8455 | 0.2719 |
| EfficientNet-B0, single checkpoint | No | 0.8253 ± 0.0024 | 0.2454 ± 0.0060 |
| EfficientNet-B0, single checkpoint | Yes | 0.8282 ± 0.0021 | 0.2493 ± 0.0074 |
| EfficientNet-B0, five checkpoints averaged | No | 0.8411 | 0.2688 |
| EfficientNet-B0, five checkpoints averaged | Yes | 0.8420 | 0.2705 |
| DenseNet-121 + EfficientNet-B0, ten-checkpoint ensemble | No | 0.8475 | 0.2759 |
| **DenseNet-121 + EfficientNet-B0, ten-checkpoint ensemble (deployed)** | **Yes** | **0.8478** | **0.2767** |

- **Ensembling** gives the largest gain: averaging five DenseNet-121 checkpoints adds 0.0125 AUROC over a single one (with TTA), and adding EfficientNet-B0 adds a further 0.0023. The deployed ensemble is 0.0148 above a single DenseNet-121 checkpoint.
- **TTA** (horizontal flip) helps single checkpoints by about 0.003 AUROC, but only 0.0003 for the full ensemble, because averaging ten models already smooths out what the flip adds.
- **DenseNet-121 vs EfficientNet-B0:** DenseNet-121 is slightly stronger on its own (0.8455 vs 0.8420 averaged, with TTA).

The performance report gives no confidence interval for these differences.

## Resolution and CLAHE experiment

At the October 30 meeting, the mentor suggested finding the input resolution with the best trade-off between accuracy and cost, and the preprocessing documentation left open what CLAHE adds. [`2026-12-05_resolution_clahe_experiments.ipynb`](../notebooks/2026-12-05_resolution_clahe_experiments.ipynb) answers both with a controlled experiment on DenseNet-121, fold 0:

- **R:** the deployed settings (224 × 224, CLAHE), trained again as the reference.
- **B:** R without CLAHE.
- **A:** R at 320 × 320.

Everything else is fixed: the same split, rebuilt and checked against the original counts; the original training code, unchanged; γ = 0; batch size 64; early stopping on validation AUROC. Each variant gets its own output folder. The rule, set before the runs, was to choose on the fold-0 validation set and only report the test split. Differences use a patient-level paired bootstrap (500 resamples, 95% confidence interval).

| Variant | Validation AUROC | Validation change vs R [95% CI] | Test AUROC (TTA) | Test change vs R [95% CI] | Test AUPRC | CPU ms per image per model | Training minutes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R: 224 px, CLAHE | 0.8296 | - | 0.8314 | - | 0.2535 | 62 | 19.7 |
| B: 224 px, no CLAHE | 0.8322 | +0.0026 [-0.0022, +0.0073] | 0.8331 | +0.0017 [-0.0026, +0.0051] | 0.2578 | 61 | 22.1 |
| A: 320 px, CLAHE | 0.8348 | **+0.0052 [+0.0007, +0.0103]** | 0.8361 | +0.0046 [-0.0006, +0.0092] | 0.2572 | 86 | 22.0 |

![Fold-0 validation AUROC per epoch for R, B and A, with the original run's best value as a dashed line](results/resolution_training_curves.png)

A peaks earliest (epoch 4) and stays above R for most of training. R ends below the original run, which shows the run-to-run variation.

![Change in test AUROC against R for each finding, for B (no CLAHE) and A (320 px)](results/resolution_per_finding_delta.png)

Results by finding are in [`per_class_test_auroc.csv`](results/per_class_test_auroc.csv), and the notebook's own report is [`resolution_clahe_results.md`](results/resolution_clahe_results.md).

- **CLAHE makes no measurable difference.** Without it, AUROC is slightly higher, but the confidence interval includes 0 on both splits. This matches the [CLAHE visibility](#clahe-visibility) result: CLAHE does not consistently make lesions stand out.
- **320 px is better, mainly for small findings.** It passes the selection rule: the validation interval is above 0. On the test split the gain is similar (+0.0046), though its interval just touches 0. The largest gains are Nodule +0.030, Pneumonia +0.019, Fibrosis +0.014 and Mass +0.014, findings whose detail is lost when the image is shrunk to 224 px. Hernia (43 positive images) and Pleural_Thickening drop.
- **The cost is 39% more CPU time per model** (86 vs 62 ms per image on the Colab CPU, one model, no Grad-CAM). If the deployed ten-model ensemble scaled the same way, its 353 ms server time would come close to the 500 ms target. Training time barely changed on the A100.
- **Run-to-run variation is about as large as the CLAHE effect.** R, trained again with the deployed settings, reached 0.8296 on validation against 0.8313 in the original run.

The deployed model keeps 224 px with CLAHE. Moving to 320 px would mean training 5 folds per architecture again, refitting temperatures and cutoffs on out-of-fold predictions, and checking the API against the 500 ms target. It is the most promising next step for accuracy, especially for nodules and masses.

## Ensemble results per finding

Positive and negative counts refer to the NIH labels on the held-out test split. Source: [`per_class_metrics.csv`](results/per_class_metrics.csv).

| Finding | Positives | Negatives | Prevalence % | AUROC | AUPRC |
| --- | --- | --- | --- | --- | --- |
| Atelectasis | 1,691 | 15,033 | 10.11 | 0.8141 | 0.3500 |
| Cardiomegaly | 426 | 16,298 | 2.55 | 0.9213 | 0.2916 |
| Effusion | 1,935 | 14,789 | 11.57 | 0.8896 | 0.5360 |
| Infiltration | 2,941 | 13,783 | 17.59 | 0.7031 | 0.3368 |
| Mass | 835 | 15,889 | 4.99 | 0.8572 | 0.3391 |
| Nodule | 930 | 15,794 | 5.56 | 0.7666 | 0.2334 |
| Pneumonia | 220 | 16,504 | 1.32 | 0.7706 | 0.0467 |
| Pneumothorax | 810 | 15,914 | 4.84 | 0.8859 | 0.3470 |
| Consolidation | 692 | 16,032 | 4.14 | 0.8288 | 0.1740 |
| Edema | 333 | 16,391 | 1.99 | 0.9022 | 0.1811 |
| Emphysema | 417 | 16,307 | 2.49 | 0.9355 | 0.3977 |
| Fibrosis | 281 | 16,443 | 1.68 | 0.8333 | 0.1230 |
| Pleural_Thickening | 497 | 16,227 | 2.97 | 0.8230 | 0.1514 |
| Hernia | 43 | 16,681 | 0.26 | 0.9386 | 0.3653 |
| **Mean** |  |  |  | 0.8478 | 0.2767 |

## Dashboard cutoffs

The viewer flags a finding when its calibrated score reaches the finding's Youden's J cutoff. Cutoffs were chosen on out-of-fold predictions. Sensitivity, specificity, and positive predictive value (PPV) below are measured on the held-out test split.

| Finding | Positives | Negatives | Cutoff | Sensitivity | Specificity | PPV |
| --- | --- | --- | --- | --- | --- | --- |
| Atelectasis | 1,691 | 15,033 | 0.1660 | 0.747 | 0.718 | 0.230 |
| Cardiomegaly | 426 | 16,298 | 0.0472 | 0.876 | 0.809 | 0.107 |
| Effusion | 1,935 | 14,789 | 0.3147 | 0.834 | 0.795 | 0.348 |
| Infiltration | 2,941 | 13,783 | 0.3533 | 0.499 | 0.782 | 0.328 |
| Mass | 835 | 15,889 | 0.0898 | 0.729 | 0.806 | 0.165 |
| Nodule | 930 | 15,794 | 0.0674 | 0.617 | 0.756 | 0.130 |
| Pneumonia | 220 | 16,504 | 0.0094 | 0.723 | 0.701 | 0.031 |
| Pneumothorax | 810 | 15,914 | 0.0947 | 0.809 | 0.816 | 0.183 |
| Consolidation | 692 | 16,032 | 0.0629 | 0.773 | 0.742 | 0.115 |
| Edema | 333 | 16,391 | 0.0576 | 0.862 | 0.801 | 0.081 |
| Emphysema | 417 | 16,307 | 0.0332 | 0.880 | 0.853 | 0.133 |
| Fibrosis | 281 | 16,443 | 0.0143 | 0.783 | 0.734 | 0.048 |
| Pleural_Thickening | 497 | 16,227 | 0.0421 | 0.755 | 0.736 | 0.080 |
| Hernia | 43 | 16,681 | 0.0013 | 0.907 | 0.827 | 0.013 |
| **Mean** |  |  | 0.0967 | 0.771 | 0.777 | 0.142 |

### Worked example

On one NIH test image, Effusion scored **0.7543** against its cutoff of **0.3147**. The viewer status is **Flagged**, and the NIH reference label is **positive**. The performance report identifies this image as cache index `102279` in `meta.csv`.

## Operating points for screening and confirmation

Besides the Youden's J cutoff used by the viewer, two more cutoffs were chosen per finding on out-of-fold predictions: one that reaches 90% sensitivity and one that reaches 90% specificity. The values below are measured on the held-out test split, so they land near, not exactly on, 90%. NPV is the share of images below the cutoff that are negative for the finding.

| Finding | Youden's J NPV | Sens 90%: sensitivity | specificity | PPV | NPV | Spec 90%: sensitivity | specificity | PPV | NPV |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Atelectasis | 0.962 | 0.914 | 0.504 | 0.172 | 0.981 | 0.473 | 0.902 | 0.352 | 0.938 |
| Cardiomegaly | 0.996 | 0.930 | 0.723 | 0.081 | 0.997 | 0.739 | 0.906 | 0.171 | 0.993 |
| Effusion | 0.973 | 0.910 | 0.686 | 0.275 | 0.983 | 0.660 | 0.901 | 0.465 | 0.953 |
| Infiltration | 0.880 | 0.911 | 0.273 | 0.211 | 0.935 | 0.299 | 0.915 | 0.430 | 0.860 |
| Mass | 0.983 | 0.917 | 0.539 | 0.095 | 0.992 | 0.588 | 0.911 | 0.258 | 0.977 |
| Nodule | 0.971 | 0.923 | 0.325 | 0.074 | 0.986 | 0.425 | 0.911 | 0.220 | 0.964 |
| Pneumonia | 0.995 | 0.918 | 0.330 | 0.018 | 0.997 | 0.382 | 0.907 | 0.052 | 0.991 |
| Pneumothorax | 0.988 | 0.898 | 0.677 | 0.124 | 0.992 | 0.711 | 0.895 | 0.256 | 0.984 |
| Consolidation | 0.987 | 0.912 | 0.518 | 0.076 | 0.993 | 0.474 | 0.906 | 0.179 | 0.976 |
| Edema | 0.997 | 0.883 | 0.762 | 0.070 | 0.997 | 0.694 | 0.905 | 0.130 | 0.993 |
| Emphysema | 0.996 | 0.916 | 0.770 | 0.093 | 0.997 | 0.842 | 0.891 | 0.165 | 0.995 |
| Fibrosis | 0.995 | 0.929 | 0.458 | 0.028 | 0.997 | 0.537 | 0.904 | 0.087 | 0.991 |
| Pleural_Thickening | 0.990 | 0.928 | 0.476 | 0.051 | 0.995 | 0.491 | 0.898 | 0.129 | 0.983 |
| Hernia | > 0.999 | 0.953 | 0.558 | 0.006 | > 0.999 | 0.860 | 0.884 | 0.019 | > 0.999 |
| **Mean** | 0.979 | 0.917 | 0.543 | 0.098 | 0.989 | 0.584 | 0.903 | 0.208 | 0.971 |

**Screening** (for example a routine check-up) should use the 90% sensitivity cutoff: it misses about one positive in ten, and an image below the cutoff is negative 98.9% of the time on average. The cost is specificity, which falls to 0.543 on average, so about half of the negative images are flagged for a second look.

**Confirming a suspected finding** should use the 90% specificity cutoff: false alarms drop and PPV roughly doubles compared with screening (0.208 vs 0.098 on average), but sensitivity falls to 0.584, so a negative result should not rule a finding out.

The viewer uses Youden's J by default as a middle ground (mean sensitivity 0.771, specificity 0.777) because it is a reading aid, not a screening or diagnostic tool; its Cutoffs card switches to the other two. PPV stays low for rare findings at every cutoff, because few images are positive to begin with; Hernia, with 43 positive test images, is the extreme case. Its Youden cutoff (0.0013) flags 2,927 test images, 39 of them positive.

Across all 14 findings, an image gets on average 6.7 flags at 90% sensitivity, 3.5 at Youden's J and 1.7 at 90% specificity, and 9.8%, 14.7% and 22.1% of those flags match the NIH label ([`operating_points.csv`](results/operating_points.csv)). Youden's J weighs a missed finding and a false flag by their rates, not by how common the finding is, so for rare findings it accepts many false flags to gain sensitivity.

The `threshold` column in [`operating_points.csv`](results/operating_points.csv) is on the uncalibrated score scale. The viewer applies the same operating points on the calibrated scale, which is why its cutoffs in the [dashboard cutoff table](#dashboard-cutoffs) differ while sensitivity and specificity are the same.

## Calibration

| Calibration | Mean ECE | Mean MCE |
| --- | --- | --- |
| Before temperature scaling | 0.0854 | 0.4905 |
| After per-finding temperature scaling | 0.0428 | 0.5857 |

Mean expected calibration error fell, while mean maximum calibration error rose. Both are measured against the NIH labels on the test split ([`calibration_summary.csv`](results/calibration_summary.csv)).

Temperature scaling divides each finding's logit by one number, fitted on out-of-fold predictions. All 14 temperatures are below 1 (0.45 to 0.85), so the scaling pushes scores away from 0.5: the raw scores were too high, and scaling mostly lowers them. ECE fell for every finding ([`calibration_per_class.csv`](results/calibration_per_class.csv)):

| Finding | Temperature | ECE before | ECE after |
| --- | --- | --- | --- |
| Atelectasis | 0.705 | 0.103 | 0.063 |
| Cardiomegaly | 0.614 | 0.075 | 0.039 |
| Effusion | 0.846 | 0.120 | 0.107 |
| Infiltration | 0.522 | 0.190 | 0.112 |
| Mass | 0.681 | 0.078 | 0.037 |
| Nodule | 0.626 | 0.083 | 0.016 |
| Pneumonia | 0.453 | 0.086 | 0.017 |
| Pneumothorax | 0.744 | 0.071 | 0.047 |
| Consolidation | 0.528 | 0.099 | 0.036 |
| Edema | 0.602 | 0.084 | 0.053 |
| Emphysema | 0.745 | 0.033 | 0.017 |
| Fibrosis | 0.593 | 0.050 | 0.011 |
| Pleural_Thickening | 0.516 | 0.110 | 0.040 |
| Hernia | 0.607 | 0.012 | 0.002 |

Two alternatives were also measured. One temperature for all findings (0.629) reached a mean ECE of 0.0458, slightly worse than one per finding. Platt scaling (a·z + b per finding) reached 0.0044 with a lower MCE (0.404), and is recorded as a backup. Per-finding temperature scaling was kept because it has one parameter per finding, which makes it hard to overfit, and because it cannot change the order of scores, so AUROC and the operating points stay exactly the same. Effusion and Infiltration remain the least calibrated findings (ECE above 0.10).

![Reliability diagram per finding, before and after temperature scaling](results/reliability_diagram.png)

Each panel plots the mean predicted score against the fraction of positive images, in quantile bins. Before scaling (blue), most findings sit below the diagonal: the raw scores are too high. Temperature scaling (orange) moves most curves toward the diagonal, especially at low scores, where most images are. In the highest bins the predicted score is still above the observed frequency for most findings; these few, sparsely populated bins are the likely reason the maximum calibration error rose.

## Subgroups

Mean AUROC on the held-out test split, by sex, age and view. Each gap is measured against the reference group, the largest group of that factor. Some groups have no positive image for Hernia (ages 0–39 and 40–59, and AP), so the means are given twice: over all findings each group has, and over the 13 findings every group shares.

| Factor | Group | Images | Mean AUROC (all available) | Mean AUROC (13 shared findings) | Gap vs reference (shared) |
| --- | --- | --- | --- | --- | --- |
| Sex | Male (reference) | 9,519 | 0.8552 | 0.8552 (14 findings) | - |
| Sex | Female | 7,205 | 0.8392 | 0.8392 (14 findings) | -0.016 |
| Age | 0–39 | 5,262 | 0.8529 | 0.8529 | +0.012 |
| Age | 40–59 (reference) | 7,263 | 0.8405 | 0.8405 | - |
| Age | 60+ | 4,198 | 0.8215 | 0.8160 | -0.025 |
| View | PA (reference) | 10,101 | 0.8386 | 0.8292 | - |
| View | AP | 6,623 | 0.8271 | 0.8271 | -0.002 |

Over the same findings the PA/AP gap almost disappears (0.0115 → 0.002): it came from Hernia, which only the PA group could score. The age gap grows slightly (60+ is 0.025 below 40–59, and 0.037 below 0–39). No mean gap comes close to 0.10 AUROC.

### Findings with a gap of 10% or more

By finding ([`subgroup_per_class_*.csv`](results/)), four gaps reach 10% of the higher AUROC:

| Finding | Factor | Higher | Lower | Gap | Relative gap |
| --- | --- | --- | --- | --- | --- |
| Infiltration | View | AP 0.734 | PA 0.639 | 0.095 | 12.9% |
| Fibrosis | Sex | Male 0.873 | Female 0.779 | 0.094 | 10.8% |
| Pneumonia | Age | 60+ 0.816 | 40–59 0.732 | 0.085 | 10.4% |
| Fibrosis | Age | 40–59 0.863 | 60+ 0.774 | 0.089 | 10.3% |

Likely causes, which the available data cannot confirm:

1. **Few positive images.** Fibrosis has 281 positive test images and Pneumonia 220 in total; split by sex or age, each group has around 100 or fewer, so its AUROC can move by several hundredths by chance. Bootstrap confidence intervals per group would show whether these gaps are real.
2. **Infiltration on AP images is easier, not harder.** AP images come mostly from patients too ill to stand; their infiltrates tend to be larger and occur with effusion or consolidation, which the model detects well. On PA images of outpatients, infiltration is often subtle, and it is the noisiest NIH label (lowest AUROC overall, 0.703).
3. **Age and disease appearance.** In patients over 60, Fibrosis overlaps with age-related changes and other chronic findings, which makes it harder to separate; pneumonia in older patients is more often extensive, which makes it easier.

Recommended next steps: confidence intervals per subgroup, positive counts in each group, and a look at a sample of the PA Infiltration errors.

## External validation

On 202 frontal images from the CheXpert validation set, the seven findings both datasets share were compared with the NIH test split. Full results are in [`external_validation_chexpert.csv`](results/external_validation_chexpert.csv).

| Finding | CheXpert positives | NIH AUROC | CheXpert AUROC | Drop |
| --- | --- | --- | --- | --- |
| Atelectasis | 75 | 0.814 | 0.846 | -0.032 |
| Cardiomegaly | 66 | 0.921 | 0.855 | +0.067 |
| Effusion | 64 | 0.890 | 0.888 | +0.001 |
| Pneumonia | 8 | 0.771 | 0.777 | -0.006 |
| Pneumothorax | 7 | 0.886 | 0.837 | +0.049 |
| Consolidation | 32 | 0.829 | 0.918 | -0.089 |
| Edema | 42 | 0.902 | 0.854 | +0.048 |
| **Mean** |  | **0.8589** | **0.8536** | **+0.005** (0.4%) |

- **The mean barely drops, but findings move in both directions.** Cardiomegaly, Edema and Pneumothorax are lower on CheXpert; Consolidation and Atelectasis are higher. With 7 and 8 positive images, the Pneumothorax and Pneumonia results are not reliable.
- **Calibration does not transfer.** Mean ECE on CheXpert is 0.119 with raw scores and 0.132 with the NIH temperatures: scaling fitted on NIH makes CheXpert scores slightly worse, so cutoffs chosen on NIH should not be reused on another hospital's images without recalibration.

The image statistics and label frequencies of the two test sets ([`domain_shift_stats_chexpert.csv`](results/domain_shift_stats_chexpert.csv)) show where the shift comes from:

| | NIH test | CheXpert validation |
| --- | --- | --- |
| Mean pixel intensity | 132.3 | 133.8 |
| Intensity standard deviation | 62.7 | 67.6 |
| Atelectasis | 10.1% | 37.1% |
| Cardiomegaly | 2.5% | 32.7% |
| Effusion | 11.6% | 31.7% |
| Pneumonia | 1.3% | 4.0% |
| Pneumothorax | 4.8% | 3.5% |
| Consolidation | 4.1% | 15.8% |
| Edema | 2.0% | 20.8% |

Brightness and contrast are almost the same, so the images themselves differ little at 224 × 224. The patients differ a lot: in the CheXpert validation set most findings are about 3 to 13 times as common (Pneumothorax is the exception), as expected for hospital patients. AUROC is not affected by prevalence, which is why it barely changes; calibrated scores and PPV do, which is why the NIH temperatures and cutoffs do not transfer. The README lists the [likely causes of domain shift](../README.md#external-validation-and-domain-shift).

## Error cases

The six false positives and six false negatives with the most confident wrong score were selected on the test split, at the Youden's J cutoff, with at most two per finding and one per image. Scores are the calibrated ensemble scores; the Grad-CAM heatmaps are the API's at the time: averaged over the five DenseNet-121 folds at their last convolution, on the image at 224 × 224 ([re-run notebook](../notebooks/2026-12-06_gradcam_rerun.ipynb)). Since #163 the API takes Grad-CAM on the whole last convolutional feature map (all 1,024 channels the classifier pools) instead of the last convolution, which adds only 32 of them. This section and [Activation outside the lungs](#activation-outside-the-lungs) will be regenerated with the re-run notebook.

The readings below come from looking at the images and heatmaps, not from a radiologist; "likely label error" means the image appears to support the model, and should be confirmed by someone qualified.

### False positives

![Grad-CAM of the six false positives](results/error_cases_fp.png)

| Case | Finding | Score | NIH labels | View | Heatmap | Reading |
| --- | --- | --- | --- | --- | --- | --- |
| FP-1 | Hernia | 0.992 | Nodule | PA | Lower mediastinum, behind the heart | Likely label error: a hiatal hernia shows there, and the same patient is flagged on a second image (FP-2) |
| FP-2 | Hernia | 0.991 | No Finding | PA | Lower mediastinum, behind the heart | Likely label error, as FP-1 |
| FP-3 | Emphysema | 0.990 | No Finding | PA | Right upper lung and right chest wall | Unclear: the right chest wall appears to contain air in the soft tissue (subcutaneous emphysema), which NIH's report-mined "Emphysema" label can also match; a label-definition problem more than a model error |
| FP-4 | Emphysema | 0.990 | No Finding | AP | Both upper lungs and the right chest wall, over many lines and wires | Possible shortcut: an intensive-care image with tubes and wires across both upper lungs; the model may react to the devices or the setting |
| FP-5 | Cardiomegaly | 0.998 | No Finding | PA | Heart | Likely label error: the heart appears enlarged |
| FP-6 | Cardiomegaly | 0.997 | No Finding | PA | Heart | Likely label error: the heart appears enlarged |

### False negatives

![Grad-CAM of the six false negatives](results/error_cases_fn.png)

| Case | Finding | Score | NIH labels | View | Heatmap | Reading |
| --- | --- | --- | --- | --- | --- | --- |
| FN-1 | Infiltration | 0.006 | Infiltration | AP | Top corners and shoulders, outside the lungs | Lungs appear clear; likely label error or a finding too subtle at 224 px. The activation is noise (see below) |
| FN-2 | Infiltration | 0.016 | Infiltration | AP | Weak, at the top corners and shoulders | Lungs appear clear; likely label error or too subtle |
| FN-3 | Effusion | 0.003 | Effusion, Pneumothorax | PA | Top edge of the image, above the lung apices | Costophrenic angles appear sharp; likely label error |
| FN-4 | Effusion | 0.003 | Atelectasis, Effusion, Nodule | AP | Top edge and the marker in the top right | No clear effusion visible; likely label error or too subtle |
| FN-5 | Atelectasis | 0.0002 | Atelectasis | PA | Left image border and bottom-left corner | Lungs appear clear; likely label error |
| FN-6 | Atelectasis | 0.002 | Atelectasis | PA | Top edge and the left shoulder | Lungs appear clear; likely label error |

### Patterns and improvements

- **Most confident errors look like label errors.** For four of the six false positives the heatmap sits on the right anatomy (heart for Cardiomegaly, behind the heart for Hernia) and the image appears to show the finding. For the false negatives the lungs appear clear. NIH labels were mined from reports, which can describe findings from earlier images, findings not visible on this one, or wording such as "subcutaneous emphysema".
- **Heatmaps of near-zero scores are not meaningful.** When the score is near 0, the gradients are tiny and the heatmap, scaled to its own maximum, shows noise; this explains why all six false-negative maps sit on the image border, corners or shoulders. They say nothing about where the model looked. The outside-the-lungs analysis is not affected, because it only uses findings scored above their cutoff.
- **One possible shortcut:** FP-4, where activation covers lines and wires on an intensive-care image.

Improvements:

1. Review a second set of errors close to the cutoff, where genuine model mistakes are more likely than label errors.
2. Have a sample of test labels checked by a radiologist, to separate model errors from label errors and measure the label noise.
3. Treat "Emphysema" carefully: exclude or separate subcutaneous emphysema in the labels.
4. Use a higher input resolution for subtle findings; the [resolution experiment](#resolution-and-clahe-experiment) already shows gains for small findings at 320 px.
5. Reduce device shortcuts, for example by masking the area outside the lungs during training or by adding more intensive-care images without the finding.

## Activation outside the lungs

For 100 test images flagged for at least one finding, the heatmap of one flagged finding was compared with an automatic lung mask (torchxrayvision's lung segmentation, widened to its convex hull so the heart and mediastinum count as inside). A case counts as "outside" when more than half of its strong activation (the top half of the heatmap) falls outside the mask. Each outside case was then given a category by looking at the heatmap.

Three runs used the same 100 images (same random seed):

| Run | Heatmap | Finding explained | Outside |
| --- | --- | --- | --- |
| First run | One DenseNet-121 fold, whole last dense block | Highest score relative to its cutoff | 19 |
| **Re-run (reported)** | **API heatmap before #163: five folds averaged, last convolution (32 channels)** | **Flagged finding with the highest score, as the viewer shows it** | **19** |
| Re-run, old rule | API heatmap | Highest score relative to its cutoff | 28 |

The old rule picks findings with tiny cutoffs: Hernia's is 0.0013, so a score of 0.002 counts as far above it, and Hernia (0.26% prevalence) made up 16 of the 100 cases. With the API heatmap that rule gives 28 outside cases; the viewer's rule gives 19. The reported result is the re-run with the viewer's rule ([`outside_lung_analysis.csv`](results/outside_lung_analysis.csv)); the old-rule run is kept for comparison ([table](results/outside_lung_analysis_ratio_rule.csv), [figure](results/outside_lung_cases_ratio_rule.png)).

![The 19 heatmaps with most of their strong activation outside the lungs (API heatmap)](results/outside_lung_cases.png)

### Categories

| Category | What the heatmap points at | Cases | Findings (score) |
| --- | --- | --- | --- |
| abdomen | Below the diaphragm, for a lung finding: stomach or bowel gas | 6 | Fibrosis ×4 (0.02–0.24), Atelectasis (0.21), Hernia (0.00) |
| background | Image border or corners, outside the body | 4 | Hernia ×2 (0.00), Infiltration (0.49), Atelectasis (0.26) |
| bone | Ribs, clavicles, spine or shoulders | 1 | Pneumothorax (0.66) |
| device | Electrodes, lines or wires | 1 | Emphysema (0.56) |
| chest wall | Soft tissue at the side of the chest | 2 | Emphysema (0.94), Atelectasis (0.61) |
| anatomy | Where the finding itself lies outside the lung mask | 4 | Hernia ×2 (behind the heart, below the diaphragm), Effusion (0.94), Pleural_Thickening (0.68) |
| none | On the lung; the mask missed part of it | 1 | Pneumothorax (0.78) |

### Is the model using shortcuts?

- **12 of the 19 point at something unrelated to the finding** (abdomen, background, bone, device). That is 12% of the 100 flagged images. These are possible shortcuts: the model may be using features such as the gas below the diaphragm, the image border or devices.
- **Shortcut-like maps go with weak flags.** Half of the 12 have scores of 0.05 or less (Fibrosis and Hernia, whose cutoffs are 0.014 and 0.0013), so the model barely flagged them. Of the 7 outside cases with a score above 0.5, five point at plausible places: the pleura, the lung base, the chest wall or the lung itself.
- **The upper abdomen is the most common pattern** (6 cases, 4 of them Fibrosis). Fibrosis is a lung finding, so this is the clearest sign of a shortcut.
- **Hernia is flagged at scores near 0.** Five of the 10 Hernia cases have scores of 0.002 or less, just above the 0.0013 cutoff. Two of their maps sit where a hiatal hernia lies; two sit on the image border.
- **Emphysema points at the chest wall and devices** (2 cases), as in the [error cases](#error-cases): the model's "Emphysema" seems to include air in the chest wall (subcutaneous emphysema).
- **"Outside" does not always mean wrong.** The lung mask leaves out the pleura, the lung bases behind the diaphragm and opaque lung, so pleural findings, effusions and some atelectasis fall partly outside it.

Possible next steps: mask or crop the area outside the lungs during training, review the very low cutoffs of Hernia and Fibrosis, and repeat this analysis on a larger sample with a radiologist.

The categories come from looking at the heatmaps, not from a radiologist.

## Heatmap localisation on the NIH boxes

How often does the heatmap point at the finding? NIH ChestX-ray14 has radiologist-drawn boxes for 8 findings. On our held-out test split there are 145 boxes on 131 images (109 patients). For each box, the pointing game checks whether the hottest pixel of the heatmap lies inside the box, and the energy share measures how much of the heatmap lies inside it. A flat heatmap would put 8% of its energy in the box. Confidence intervals come from a bootstrap over patients (2,000 resamples). Full results: [Grad-CAM localisation report](results/gradcam_localization_results.md) and the [notebook](../notebooks/2026-12-06_gradcam_localization.ipynb).

| Heatmap | Pointing game [95% CI] | Energy in box [95% CI] | CPU time vs API |
| --- | --- | --- | --- |
| **API (since #166)**: 5 DenseNet folds, full final feature map | **0.359** [0.276, 0.445] | **0.234** [0.185, 0.283] | 1.00× |
| API before #166: last convolution only | 0.352 [0.269, 0.435] | 0.172 [0.136, 0.211] | 1.01× |
| Third dense block (14 × 14) | 0.497 [0.407, 0.590] | 0.170 [0.140, 0.202] | 1.09× |

- **The API heatmap points into the box for 36% of boxes**: 91% for Cardiomegaly, a large finding, but 8% for Nodule, whose boxes cover 0.6% of the image and are too small for a 7 × 7 map.
- **#166 put more of the heatmap inside the box** (+0.062, CI above 0) without changing the pointing game.
- **Heatmaps of findings below their cutoff point at the box only 5% of the time** (1 of 20 boxes), against 41% for flagged findings (difference +0.358 [+0.246, +0.464]). Their energy in the box is no better than a flat heatmap.
- **The third dense block points at the box more often** (+0.138 [+0.062, +0.217]) at almost the same CPU time and passes the decision rule written before the run. But less of its heatmap lies in the box (−0.064, CI below 0). The API is unchanged; switching is a team decision.

The boxes are few, and the same test boxes were used to measure and to choose, so these numbers are a first measurement.

## Original evaluation outputs

The team's report identifies these exports in `cxr_cad/results/` on the team Drive. The [notebook output guide](../notebooks/README.md#where-each-result-comes-from) maps them to the steps that generate them.

| Result | Export | In this repository |
| --- | --- | --- |
| Prevalence and class weights | `prevalence_table.csv` | [copy](results/prevalence_table.csv) |
| Co-occurrence | `cooccurrence_heatmap.png` | [copy](results/cooccurrence_heatmap.png) |
| CLAHE visibility | `clahe_summary.csv` | [copy](results/clahe_summary.csv) |
| Model comparison | `model_comparison.csv` | [copy](results/model_comparison.csv) |
| Ensemble AUROC and AUPRC by finding | `per_class_metrics.csv` | [copy](results/per_class_metrics.csv) |
| Youden's J, sensitivity, and specificity operating points | `operating_points.csv`, `operating_points_mean.csv` | [per finding](results/operating_points.csv), [mean](results/operating_points_mean.csv) |
| Calibration | `calibration_summary.csv`, `calibration_per_class.csv`, `reliability_diagram.png` | [summary](results/calibration_summary.csv), [per finding](results/calibration_per_class.csv), [reliability diagram](results/reliability_diagram.png) |
| Quality filter | `reports/quality_filter_report.txt`, `quality_filter_hist.png` | [report](results/quality_filter_report.txt), [histogram](results/quality_filter_hist.png) |
| CLAHE examples | `reports/clahe_examples.png` | [copy](results/clahe_examples.png) |
| Domain shift statistics | `domain_shift_stats_chexpert.csv` | [copy](results/domain_shift_stats_chexpert.csv) |
| Temperatures and cutoffs of the deployed bundle | `final_config.json` | [`tests/models/data/final_config.json`](../tests/models/data/final_config.json) (identical to the bundle's `inference_config.json`) |
| Subgroups | `subgroup_summary.csv` | [copy](results/subgroup_summary.csv) |
| Worked example and threshold metrics | `final_predictions.npz` and the corresponding row in `meta.csv` | Not copied (contains predictions for every test image) |
| External validation | `external_validation_chexpert.csv` | [copy](results/external_validation_chexpert.csv) |
| Patient leakage check | `reports/leakage_check.txt` | [copy](results/leakage_check.txt) |
| Focal loss γ experiment | `reports/gamma_experiment.csv` | [copy](results/gamma_experiment.csv) |
| Resolution and CLAHE variants | `per_class_test_auroc.csv` | [copy](results/per_class_test_auroc.csv) |
| Subgroups by finding | `subgroup_per_class_age.csv`, `_sex.csv`, `_view.csv` | [age](results/subgroup_per_class_age.csv), [sex](results/subgroup_per_class_sex.csv), [view](results/subgroup_per_class_view.csv) |
| Error cases (API heatmap) | `reports_gradcam_5fold/error_cases_fp.csv`, `error_cases_fn.csv`, `error_cases_fp.png`, `error_cases_fn.png` | [FP table](results/error_cases_fp.csv), [FN table](results/error_cases_fn.csv), [FP figure](results/error_cases_fp.png), [FN figure](results/error_cases_fn.png) |
| Activation outside the lungs (first run, single fold) | `reports/outside_lung_analysis.csv`, `outside_lung_cases.png` | [table](results/outside_lung_analysis_single_fold.csv), [figure](results/outside_lung_cases_single_fold.png) |
| Activation outside the lungs (re-run, API heatmap) | `reports_gradcam_5fold/outside_lung_analysis.csv`, `outside_lung_cases.png` | [table](results/outside_lung_analysis.csv), [figure](results/outside_lung_cases.png) |
| Activation outside the lungs (re-run, old selection rule) | `reports_gradcam_5fold/ratio_rule/` | [table](results/outside_lung_analysis_ratio_rule.csv), [figure](results/outside_lung_cases_ratio_rule.png) |
| Cross-validation | `reports/cv_densenet121_g0.csv`, `cv_efficientnet_b0_g0.csv` | [DenseNet-121](results/cv_densenet121_g0.csv), [EfficientNet-B0](results/cv_efficientnet_b0_g0.csv) |

