[English](README.md) | [한국어](README.ko.md)

# Notebooks

## `2026-12-05_resolution_clahe_experiments.ipynb`: resolution and CLAHE experiment

A self-contained Colab notebook (about 2.5 to 3.5 hours on an A100) that retrains DenseNet-121 on fold 0 three times: with the deployed settings (224 × 224, CLAHE), without CLAHE, and at 320 × 320. It downloads NIH ChestX-ray14 from Kaggle (token from the Colab secret `KAGGLE_API_TOKEN`), rebuilds the same split, and copies the training modules from `cxr_cad_colab.ipynb` unchanged, adding only `experiments.py` for the comparison, bootstrap and latency measurements. Results go to `cxr_cad_experiments/2026-12-05/` on Google Drive and are summarised in the [resolution and CLAHE experiment](../docs/model-evaluation-results.md#resolution-and-clahe-experiment). The outputs are kept in the notebook because they hold the results; they contain no X-ray images or patient information.

## `2026-12-06_gradcam_rerun.ipynb`: Grad-CAM analyses with the deployed heatmap

Re-runs the error-case and outside-the-lungs analyses with the heatmap the API shows (Grad-CAM on the last convolutional feature map of the five DenseNet-121 folds, averaged), using `src/xai/gradcam.py` from this repository. It trains and predicts nothing: it reads the original run's metadata, image cache, checkpoints and saved test predictions from `WORK_DIR` on Google Drive and writes to a new `reports_gradcam_5fold` folder there. It needs a GPU runtime and about 15 to 30 minutes. If the repository is private, add a GitHub token as the Colab secret `GITHUB_TOKEN`.

## `2026-12-06_gradcam_localization.ipynb`: Grad-CAM localisation on the NIH boxes

Measures how well the dashboard heatmap points at the finding (issue #153). It uses the radiologist-drawn NIH bounding boxes on images of the held-out test split and reports the pointing game (hottest pixel inside the box), the share of heatmap energy inside the box and IoU. It compares the API heatmap (Grad-CAM on DenseNet-121's full final feature map, since #166) with the heatmap the API showed before #166 (last convolution only) and with five variants: flip TTA, Grad-CAM++, the third dense block at 14 × 14, all ten ensemble models, and a single fold. The notebook checks that the `current` variant equals the API heatmap, and pins the repository to the commit that merged #166. The notebook also compares flagged findings with findings below their cutoff, and times each variant on CPU. A decision rule, written in the notebook before the run, says when a variant may replace the API heatmap. It trains nothing: the deployed ensemble is downloaded from Hugging Face at the pinned release and checked with its SHA-256. The split comes from the 2026-12-05 experiment folder on Google Drive. The 224 × 224 images come from that run's image cache if it is on Drive; otherwise the notebook downloads the NIH zip from Kaggle and builds only the test-split images with boxes, with the same steps. `BBox_List_2017.csv` also comes from Kaggle (Colab secret `KAGGLE_API_TOKEN`). Any GPU runtime works; a run takes about 10 to 20 minutes, plus about 10 minutes for the Kaggle download. Results go to `cxr_cad_experiments/2026-12-06-gradcam/` on Drive and are summarised in the [Grad-CAM localisation report](../docs/results/gradcam_localization_results.md). The outputs of the 2026-12-09 run are kept in the notebook, except the example figure, which shows NIH images.

## `cxr_cad_colab.ipynb`: training and evaluation pipeline

This notebook trains and evaluates the VisionX models on Google Colab. It produces the figures and tables in the [README results](../README.md#results).

### Before you start

- A Colab **GPU runtime** (A100, L4 or T4). A full run trains 5 folds for each of 2 architectures, plus the γ experiment, and takes many hours. Every step is resumable: finished caches and folds are skipped after a runtime restart.
- **NIH ChestX-ray14** as a zip on Google Drive. Reading 112,120 PNGs directly from Drive is slow, so unzip to the Colab disk first, for example `!unzip -q /content/drive/MyDrive/nih.zip -d /content/nih`. The code finds `Data_Entry_2017.csv` and the images anywhere under that folder.
- For external validation, **CheXpert-v1.0-small** (or PadChest), unzipped to `/content/chexpert`.

### Run it

1. Open the notebook in Colab and mount Google Drive (first cell).
2. Set the two paths in section 1:
   - `NIH_ROOT`: the unzipped dataset, such as `/content/nih`.
   - `WORK_DIR`: a Drive folder for checkpoints, predictions and reports, such as `/content/drive/MyDrive/cxr_cad`.
3. Run the cells from top to bottom. The order is: data preparation, CLAHE analysis, γ experiment, 5-fold cross-validation for DenseNet-121 and EfficientNet-B0, evaluation on the fixed test set, per-finding table, Grad-CAM analysis, external validation.
4. The last cell zips `reports/` and `results/` to Google Drive.

Settings such as batch size, epochs, patience, the quality-filter limits and the CLAHE parameters are in [`src/config.py`](../src/config.py), and every path can also be set with an environment variable (`NIH_ROOT`, `WORK_DIR`).

### Where each result comes from

| Output in `WORK_DIR` | README section |
| --- | --- |
| `reports/quality_filter_report.txt`, `leakage_check.txt`, `prevalence_table.csv`, `cooccurrence_heatmap.png` | [Data preparation](../README.md#data-preparation) |
| `reports/clahe_summary.csv`, `clahe_examples.png` | [Data preparation](../README.md#data-preparation) |
| `reports/gamma_experiment.csv`, `best_gamma.json` | [Training and focal loss](../README.md#training-and-focal-loss) |
| `reports/cv_<architecture>_g<γ>.csv` | [Model comparison](../README.md#model-comparison) (folds) |
| `results/model_comparison.csv` | [Model comparison](../README.md#model-comparison) (single vs ensemble, TTA) |
| `results/per_class_metrics.csv`, `section_2_3_per_finding.md` | [Model comparison](../README.md#model-comparison) (each finding) |
| `results/operating_points.csv`, `operating_points_mean.csv` | [Operating points](../README.md#operating-points) |
| `results/calibration_summary.csv`, `reliability_diagram.png` | [Calibration](../README.md#calibration) |
| `results/subgroup_summary.csv`, `subgroup_per_class_*.csv` | [Subgroups](../README.md#subgroups) |
| `results/external_validation_chexpert.csv`, `domain_shift_stats_chexpert.csv` | [External validation](../README.md#external-validation-and-domain-shift) |
| `reports/error_cases_fp.*`, `error_cases_fn.*`, `outside_lung_analysis.csv`, `outside_lung_cases.png` | [Grad-CAM and error analysis](../README.md#grad-cam-and-error-analysis) |
| `results/final_config.json` | Temperatures and cutoffs, packed into the model bundle that the API loads |

The CheXpert cell reads `valid.csv` by default, which has 202 frontal images. For a larger external test, point it at `train.csv`; a sample of 5,000 images is drawn.

### Notes

- Section 2 of the notebook writes its own copies of the modules in `src/` to `/content/src` with `%%writefile`, so Colab needs no clone of the repository. If you change a module in `src/`, update the matching cell too, or the notebook will run the old code.
- Some result columns, such as the reading of each γ value, the error-case causes and the categories of heatmaps outside the lungs, are left empty for a person to fill in.
- Clear all outputs before committing, so that no chest X-ray images or patient information end up in Git.
