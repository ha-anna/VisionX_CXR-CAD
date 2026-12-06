# VisionX_CXR-CAD

Multi-label chest X-ray disease detection using NIH ChestX-ray14, DenseNet-121, EfficientNet-B0, Grad-CAM, FastAPI, and Streamlit.

> **Educational project, not for diagnosis.** VisionX is a student capstone prototype. Its scores are measured against the NIH ChestX-ray14 labels, which were extracted automatically from radiology reports and contain errors. They are not clinical performance figures, and the final diagnosis must be made by a medical professional.

**Try it:** [VisionX dashboard](https://visionx-viewer.onrender.com/) · [API status page](https://api.visionx.haanna.com/) · [API reference (Swagger UI)](https://api.visionx.haanna.com/docs)

Upload a PNG, JPEG or DICOM chest X-ray. VisionX scores 14 findings, flags the ones above their cutoff, shows a Grad-CAM heatmap for any finding, and exports a Korean or English PDF report. Every requirement of the project brief is mapped to where it is met in the [requirements checklist](docs/requirements-checklist.md).

## Results

Internal model performance was measured on the fixed NIH ChestX-ray14 test set of 16,724 images from 4,621 patients. Calibration temperatures and decision thresholds were fitted on out-of-fold predictions from the training set. AUROC and AUPRC are averaged over the 14 findings. The [model evaluation results](docs/model-evaluation-results.md) identify the checkpoints, test split and source exports for model bundle `2026_11_23_ensemble`.

The results come from the training and evaluation code in [`src/`](src/), run with [the Colab notebook](notebooks/cxr_cad_colab.ipynb); the source files are in [`docs/results/`](docs/results/).

### Targets

| Requirement | Target | Result | Source |
| --- | --- | --- | --- |
| Mean AUROC | ≥ 0.80 | **0.8478** (ensemble) | [Model comparison](docs/model-evaluation-results.md#model-comparison) |
| Calibration error (mean ECE) | ≤ 0.10 after temperature scaling | **0.0428** (0.0854 before scaling) | [Calibration](docs/model-evaluation-results.md#calibration) |
| Inference time per image | ≤ 500 ms | **353 ms** server median for scores (p95 376 ms), 475 ms median end to end over HTTPS | [Benchmark](docs/performance/2026-12-05_03-03-33_43cb2c5.md) |
| Subgroup gaps (sex, age, view) | Analyse causes of gaps ≥ 0.10 AUROC | Largest mean gap 0.025 (age 60+ vs 40–59, same 13 findings); 4 single-finding gaps reach 10% and are analysed | [Subgroups](docs/model-evaluation-results.md#subgroups) |
| External validation | CheXpert or PadChest | CheXpert, 7 shared findings: 0.8536 vs 0.8589 on NIH | [External validation](docs/model-evaluation-results.md#external-validation) |

The inference target is met by the scores. `/predict` also returns a Top-1 heatmap by default, which takes 658 ms on the server; the dashboard therefore asks for scores first (`include_heatmap=false`) and requests heatmaps separately. Timings come from 30 requests per mode against the production server; see the [benchmark report](docs/performance/2026-12-05_03-03-33_43cb2c5.md).

### Model comparison

| Model | Without TTA | With flip TTA |
| --- | --- | --- |
| DenseNet-121, single checkpoint (mean of 5) | 0.8299 | 0.8330 |
| EfficientNet-B0, single checkpoint (mean of 5) | 0.8253 | 0.8282 |
| DenseNet-121, 5 checkpoints averaged | 0.8446 | 0.8455 |
| EfficientNet-B0, 5 checkpoints averaged | 0.8411 | 0.8420 |
| **VisionX ensemble: 5 DenseNet-121 + 5 EfficientNet-B0, soft voting** | 0.8475 | **0.8478** |

Mean AUROC on the test set. Averaging five DenseNet-121 checkpoints adds 0.0125 AUROC over a single one, and adding EfficientNet-B0 adds a further 0.0023; the deployed ensemble is 0.0148 above a single DenseNet-121 checkpoint. Flip TTA adds about 0.003 to a single checkpoint but only 0.0003 to the full ensemble. AUPRC and standard deviations are in the [model comparison results](docs/model-evaluation-results.md#model-comparison).

Five-fold cross-validation, validation AUROC (mean ± std): DenseNet-121 **0.8322 ± 0.0031**, EfficientNet-B0 **0.8274 ± 0.0027**. The folds agree closely; see the [table for each fold](docs/model-evaluation-results.md#cross-validation).

**Resolution and CLAHE:** a controlled DenseNet-121 experiment on fold 0 ([notebook](notebooks/2026-12-05_resolution_clahe_experiments.ipynb)) retrained the deployed settings, the same without CLAHE, and the same at 320 × 320. Removing CLAHE made no measurable difference. Training at 320 px raised validation AUROC by 0.0052 (95% CI +0.0007 to +0.0103) and test AUROC by 0.0046, with the largest gains for small findings (Nodule +0.030, Pneumonia +0.019), at 39% more CPU time per model. The deployed model keeps 224 px with CLAHE; 320 px is the most promising next step. See the [resolution and CLAHE experiment](docs/model-evaluation-results.md#resolution-and-clahe-experiment).

The [ensemble results per finding](docs/model-evaluation-results.md#ensemble-results-per-finding) show test counts, AUROC and AUPRC for all 14 findings. AUROC ranges from 0.7031 for Infiltration to 0.9386 for Hernia, which had 43 positive test images. For a single DenseNet-121 checkpoint by finding, see variant R of the [resolution and CLAHE experiment](docs/model-evaluation-results.md#resolution-and-clahe-experiment).

### Data preparation

- **Dataset:** NIH ChestX-ray14, 112,120 images from 30,805 patients. 14 findings are multi-hot encoded; "No Finding" is a row with all 14 labels at 0.
- **Quality filter:** images that are too dark, too bright or too flat (mean brightness outside 20–235, or standard deviation below 10) are removed. 5 images were removed, all for low contrast, leaving 112,115 ([report and histogram](docs/model-evaluation-results.md#model-and-split)).
- **Split:** by patient, 85% train (95,391 images, 26,184 patients) and 15% fixed test (16,724 images, 4,621 patients), then 5-fold GroupKFold inside train. The [leakage check](docs/results/leakage_check.txt) confirms that no patient is in two sets, for the test split and for every fold.
- **Preprocessing:** CLAHE (clip limit 2.0, 8 × 8 tiles), resize to 224 × 224, ImageNet normalisation. DICOM files are read with pydicom, and patient identifiers are removed before anything else happens.
- **Prevalence:** from 17.7% (Infiltration) down to 0.2% (Hernia); 53.8% of images have no finding. The loss weights each finding by the square root of its negative-to-positive ratio, so rare findings count more without Hernia (ratio 517) dominating. Findings often co-occur, most often Effusion with Infiltration (4,000 images). See the [prevalence table and co-occurrence heatmap](docs/model-evaluation-results.md#data-preparation).
- **CLAHE:** measured on NIH lesion boxes, CLAHE improved lesion contrast in about half of Effusion and Nodule cases and worsened it in the rest, and lowered it in 88% of Cardiomegaly cases, where the box covers a large structure. See the [CLAHE visibility comparison](docs/model-evaluation-results.md#clahe-visibility).

### Training and focal loss

DenseNet-121 (ImageNet weights) with a 14-output sigmoid head, a hand-written focal loss with class weights from prevalence, AdamW with cosine annealing, and early stopping on validation AUROC (patience 5). EfficientNet-B0 is trained the same way.

| Focal loss γ | Mean AUROC | Mean AUPRC | ECE | Reading |
| --- | --- | --- | --- | --- |
| **0 (class-weighted BCE)** | **0.8313** | **0.2669** | **0.084** | Best on all three; chosen |
| 1 | 0.8307 | 0.2666 | 0.152 | Same ranking, calibration much worse |
| 2 | 0.8249 | 0.2511 | 0.215 | Ranking and calibration both worse |

Validation results of DenseNet-121 on fold 0. Focal loss did not help here: the class weights already handle the imbalance, many of the "hard" examples it emphasises are NIH label errors, and pushing confident scores toward the middle nearly triples the calibration error at γ = 2. See the [γ experiment](docs/model-evaluation-results.md#focal-loss-γ-experiment).

### Operating points

Each finding has three cutoffs, chosen on out-of-fold validation predictions, never on the test set:

| Criterion | Use | Why |
| --- | --- | --- |
| Youden's J (maximum sensitivity + specificity − 1) | Default in the viewer | Balanced trade-off for a reading aid |
| Sensitivity 90% | Screening, such as routine check-ups | Missing a disease costs more than a follow-up test; more false positives are accepted |
| Specificity 90% | Confirming a suspected finding | Avoids unnecessary tests and patient anxiety; some positives may be missed |

The [dashboard cutoff table](docs/model-evaluation-results.md#dashboard-cutoffs) gives the Youden's J cutoff, sensitivity, specificity and PPV for all 14 findings. In [one Effusion example](docs/model-evaluation-results.md#worked-example), the viewer flagged a score of 0.7543 against a cutoff of 0.3147. The NIH reference label was positive. At the 90% sensitivity cutoff, mean specificity falls to 0.543 but an image below the cutoff is negative 98.9% of the time, which suits screening. At the 90% specificity cutoff, mean PPV rises from 0.098 to 0.208 but sensitivity falls to 0.584, so a negative result should not rule a finding out. All three operating points, with NPV, are in the [operating point table](docs/model-evaluation-results.md#operating-points-for-screening-and-confirmation).

### Calibration

Temperature scaling, fitted separately for each finding on out-of-fold predictions, lowered the mean expected calibration error (ECE) from 0.0854 to 0.0428, and lowered it for every one of the 14 findings. The maximum calibration error (MCE) increased, so the improvement is on average rather than in every score range: the [reliability diagram](docs/results/reliability_diagram.png) shows most curves moving toward the diagonal at low scores, while the few highest-score bins still overestimate.

### Subgroups

The evaluation compares held-out test images by sex (male, female), age (0–39, 40–59, 60+) and view (PA, AP). Mean AUROC against the largest group of each factor:

| Factor | Groups (mean AUROC) | Largest gap |
| --- | --- | --- |
| Sex | Male 0.8552 · Female 0.8392 | 0.016 |
| Age | 0–39 0.8529 · 40–59 0.8405 · 60+ 0.8160 | 0.025 (0.037 between 0–39 and 60+) |
| View | PA 0.8292 · AP 0.8271 | 0.002 |

Age and view means are over the 13 findings every group shares, because some age and view groups have no positive Hernia image; sex means use all 14. Over all available findings the PA/AP gap looked larger (0.012), only because of Hernia. No mean gap comes close to 0.10 AUROC. By finding, four gaps reach 10%: Infiltration is harder on PA than AP images (0.639 vs 0.734), Fibrosis is harder in women and in patients over 60, and Pneumonia is harder at ages 40–59 than over 60. Few positive images per group (Fibrosis and Pneumonia have under 300 in total) are the most likely cause; the [subgroup analysis](docs/model-evaluation-results.md#findings-with-a-gap-of-10-or-more) gives the other likely causes.

### External validation and domain shift

On 202 frontal images from the CheXpert validation set, the ensemble scored 0.8536 mean AUROC on the 7 findings both datasets share, against 0.8589 on NIH for the same findings: a drop of 0.0053. The sample is small, so results for individual findings are not reliable.

Sources of domain shift between the two datasets:

1. **Hospital and equipment:** NIH images come from the NIH Clinical Center; CheXpert comes from Stanford Hospital, with different scanners and acquisition settings.
2. **Labels:** NIH labels were mined automatically from radiology reports, while each CheXpert validation label is the majority vote of three board-certified radiologists ([CheXpert paper](https://arxiv.org/abs/1901.07031)). The external test therefore has cleaner labels than the NIH test, so part of any difference can come from NIH label noise rather than from the model.
3. **Patients and views:** the CheXpert validation images come from much sicker patients. Cardiomegaly is 13 times as common as in the NIH test set (32.7% vs 2.5%), Edema 10 times (20.8% vs 2.0%) and Atelectasis almost 4 times. AUROC is not affected by prevalence, but calibrated scores and PPV are, which is why the NIH calibration does not transfer.
4. **Image processing:** the datasets differ in resolution, file format and contrast processing. After resizing to 224 × 224 the difference is small: mean intensity 132 vs 134, standard deviation 63 vs 68 ([domain shift statistics](docs/model-evaluation-results.md#external-validation)).

By finding, Cardiomegaly (-0.067), Edema and Pneumothorax drop on CheXpert while Consolidation and Atelectasis rise, so the small mean drop hides shifts in both directions. Calibration does not transfer: applying the NIH temperatures raises CheXpert's mean ECE from 0.119 to 0.132. See the [external validation results](docs/model-evaluation-results.md#external-validation). The CheXpert validation set is small (202 frontal images); the notebook can also sample 5,000 images from the CheXpert training set, whose labels come from a report labeller.

### Grad-CAM and error analysis

Heatmaps use Grad-CAM on the last convolution layer of DenseNet-121, averaged over the five folds. EfficientNet-B0 is not included in the heatmap. The scores use flip TTA, but the heatmaps are computed on the original image only, so the left/right position of findings such as Cardiomegaly is not mixed with the flipped view.

On 100 flagged test images, **19 heatmaps** had more than half of their strong activation outside the lungs, estimated with an automatic lung segmentation. Reviewing each one:

- **12 point at something unrelated to the finding** (12% of the flagged images): the upper abdomen below the diaphragm (6, mostly Fibrosis), the image border (4), a bone or a device (1 each). These are possible shortcuts.
- **They mostly come with weak flags.** Half of them score 0.05 or less, just above the very low Fibrosis and Hernia cutoffs. Of the 7 outside cases scored above 0.5, five point at plausible places: the pleura, the lung base, the chest wall or the lung itself.
- **The rest are plausible** (7): the pleura for Pleural_Thickening and Effusion, the area of a hiatal hernia, the chest wall, or lung that the mask missed.

See [activation outside the lungs](docs/model-evaluation-results.md#activation-outside-the-lungs), which also compares the first, single-fold run.

The six most confident false positives and six most confident false negatives were reviewed on their Grad-CAM heatmaps (see [error cases](docs/model-evaluation-results.md#error-cases)):

- **Most look like label errors.** For four of the false positives, the heatmap sits on the right anatomy and the image appears to show the finding: an enlarged heart for Cardiomegaly, and the area behind the heart for Hernia, flagged on two images of the same patient. For the false negatives, the lungs appear clear.
- **One possible shortcut:** an Emphysema false positive on an intensive-care image, with activation over tubes and wires.
- **Report wording:** an Emphysema false positive appears to show air in the chest-wall soft tissue (subcutaneous emphysema), which the report-mined label can also match.
- **Heatmaps of near-zero scores are noise.** For missed findings they light up image corners and borders, so they say nothing about where the model looked.

These readings are not a radiologist's. Both analyses use the API's heatmap and can be repeated with the [re-run notebook](notebooks/2026-12-06_gradcam_rerun.ipynb). Suggested next steps: mask or crop the area outside the lungs during training, review the very low Hernia and Fibrosis cutoffs, train at a higher resolution, review errors close to the cutoff, and have a sample of test labels checked by a radiologist.

## Run with Docker

The API image downloads the trained ensemble from the team's private Hugging Face repository while it builds. You need a Hugging Face read token with access to it and the release values `HF_REPO_ID`, `HF_REVISION`, `MODEL_ARCHIVE_NAME` and `MODEL_ARCHIVE_SHA256`; ask the team leader for both. Never commit the token.

These steps were last checked on December 6, 2026, on a Mac with Docker Desktop. Run them in a terminal on your computer, not inside the Dev Container.

1. Start Docker. If the development setup is running, stop it so ports 8000 and 8501 are free: `docker compose down`.

2. Save the token in a file outside the repository (or as `hf_token` in the repository root, which Git ignores), put its path and the release values in `.env` (see [`.env.example`](.env.example)), and load them:

   ```bash
   set -a; source .env; set +a
   export MODEL_BUNDLE_DIR=/workspace/models/2026_11_23_ensemble
   ```

3. Build the API and dashboard images. The API build downloads PyTorch and the model and checks the archive's SHA-256; the first build takes several minutes, and the image is about 5 GB.

   ```bash
   docker build --target production --secret id=hf_token,src="$HF_TOKEN_FILE" \
     --build-arg HF_REPO_ID --build-arg HF_REVISION --build-arg MODEL_ARCHIVE_NAME \
     --build-arg MODEL_ARCHIVE_SHA256 --build-arg MODEL_BUNDLE_DIR \
     -t visionx-api .
   docker build -f Dockerfile.streamlit -t visionx-dashboard .
   ```

4. Start both on a shared network. If containers with these names exist from an earlier run, remove them first with `docker rm -f visionx-api visionx-dashboard`.

   ```bash
   docker network create visionx
   docker run -d --name visionx-api --network visionx -p 127.0.0.1:8000:8000 visionx-api
   docker run -d --name visionx-dashboard --network visionx -p 127.0.0.1:8501:8501 \
     -e API_URL=http://visionx-api:8000 visionx-dashboard \
     python -m streamlit run src/dashboard/app.py --server.address=0.0.0.0 --server.port=8501
   ```

5. Check the API. Once the ten models are loaded and the warm-up prediction has passed, `/health` reports:

   ```bash
   curl -s http://localhost:8000/health
   # {"status":"ok","model_loaded":true,"mode":"ensemble","model_version":"2026_11_23_ensemble"}
   ```

   Then open http://localhost:8501 for the dashboard and http://localhost:8000/docs for the Swagger UI.

6. Try a prediction from the command line. For the synthetic DICOM sample, the top finding is Effusion with a score of about 0.85, above its cutoff of 0.31:

   ```bash
   curl -s -F "file=@samples/sample-xray.dcm" "http://localhost:8000/predict?include_heatmap=false"
   ```

7. Stop everything:

   ```bash
   docker rm -f visionx-dashboard visionx-api && docker network rm visionx
   ```

For development, `make download-models` downloads the same bundle into `models/` using the values in `.env`, and `make docker-up` starts the API and dashboard with the repository mounted (see [`compose.yaml`](compose.yaml)).

## Reproduce training and evaluation

The training and evaluation code is in [`src/`](src/), and [`notebooks/cxr_cad_colab.ipynb`](notebooks/cxr_cad_colab.ipynb) runs it end to end on a Google Colab GPU: data preparation, the focal-loss γ experiment, 5-fold cross-validation of both architectures, evaluation on the fixed test set, Grad-CAM analysis and external validation. The [notebook guide](notebooks/README.md) lists what to download, the two paths to set, and which output file feeds each part of the results above.

To score a single image outside the API with the checkpoints of a training run (`WORK_DIR` must contain `ckpt/` and `results/final_config.json`):

```bash
python -m src.models.predict --image samples/sample-xray.dcm --work-dir <WORK_DIR> --model-version 2026_11_23_ensemble
```

## Project Structure

```text
src/
  config.py     training and evaluation settings (paths from environment variables)
  data/         label list, NIH metadata, quality filter, patient-wise splits, CLAHE analysis
  models/       architectures, focal loss, training, ensemble inference, standalone prediction
  evaluation/   metrics, operating points, calibration, subgroups, per-finding and external validation
  xai/          Grad-CAM error cases and outside-the-lungs analysis
  api/          FastAPI inference service
  dashboard/    Streamlit dashboard
tests/          automated tests (mirror the src/ layout)
configs/        label order, preprocessing baseline, split settings, recorded model scores
notebooks/      Colab notebooks: training and evaluation pipeline, resolution and CLAHE experiment, Grad-CAM re-run
scripts/        model download, benchmark, sample DICOM and smoke-check scripts
samples/        synthetic DICOM sample with fake patient details
deploy/         production Compose file for the VPS
docs/           project, API, dashboard and workflow documentation; evaluation results in docs/results/
data/           local datasets — ignored by Git
models/         local weights and checkpoints — ignored by Git
```

Datasets, model weights (`*.pt`, `*.pth`, `*.ckpt`, `*.onnx`), and generated outputs (`outputs/`, `predictions/`, `gradcam_outputs/`, `runs/`, `wandb/`) are excluded by `.gitignore`. Never commit patient data.

## Documentation

| Guide | Contents |
| --- | --- |
| [Documentation index](docs/README.md) | Overview of the project guides |
| [Requirements checklist](docs/requirements-checklist.md) | Each project requirement and where it is met |
| [Model evaluation results](docs/model-evaluation-results.md) | Full evaluation tables and figures for the deployed model |
| [API](docs/api/README.md) | Architecture, endpoints, model management, configuration, security, and operations |
| [Streamlit dashboard](docs/dashboard/README.md) | Architecture, user workflow, local development, configuration, and troubleshooting |
| [Deployment overview](docs/deployment.md) | API and dashboard hosting and deployment |
| [Dataset](docs/dataset/nih-chestxray14.md) | NIH ChestX-ray14 dataset documentation |
| [GitHub workflow](docs/github-workflow/README.md) | Contribution and collaboration conventions |
| [Performance benchmarks](docs/performance/README.md) | Running benchmarks, interpreting timings, and comparing deployments |

## Development commands

Run these from the repository root inside the Dev Container:

| Command | Purpose |
| --- | --- |
| `make help` | Show the command help |
| `make install` | Install dependencies from `requirements.txt` |
| `make download-models` | Download the production model bundle from Hugging Face into `models/` (needs the `HF_*` and `MODEL_ARCHIVE_*` values in `.env`) |
| `make sample-dicom` | Recreate the synthetic DICOM sample `samples/sample-xray.dcm` from the PNG sample |
| `make lint` | Check Python lint rules |
| `make lint-fix` | Automatically fix supported lint issues |
| `make format` | Format Python files |
| `make format-check` | Check formatting without changing files |
| `make typecheck` | Check types in `src/` |
| `make test` | Run tests in `tests/` |
| `make check` | Run lint, formatting verification, type checking, and tests |
| `make dashboard` | Start the Streamlit dashboard locally on port `8501` |
| `make api` | Start FastAPI locally on port `8000` with auto-reload |
| `make docker-build` | Build Docker Compose service images |
| `make docker-up` | Build images and start Docker Compose services in the background |
| `make docker-down` | Stop and remove Docker Compose containers and networks |
| `make docker-logs` | Follow logs from Docker Compose services |
| `make benchmark-api` | Benchmark API response times and generate a Markdown report; requires `API_URL` and `BENCHMARK_COMMIT` |

Run these commands from the project root. Docker commands require Docker to be running (for example, through Docker Desktop on macOS). Press `Ctrl+C` to stop following logs; the services will keep running.

Ruff and mypy use the settings in `pyproject.toml`.
`make check` stops on the first failure and does not modify files.

Dependencies are installed during the container build, so `make install`
is usually only needed after changing `requirements.txt`.

## API performance benchmark

`make benchmark-api` measures the deployed API in two modes, with and without the Top-1 heatmap, and writes a dated report to [`docs/performance/`](docs/performance/). It needs `API_URL` and `BENCHMARK_COMMIT`; see the [benchmark guide](docs/performance/README.md) for options and how to read the timings.

## Contributing

Before starting a task, read the [GitHub Workflow Guides](docs/github-workflow/README.md) for commit style, task creation, branch naming, pull requests, reviews, and conflict resolution.

## Team

We are a team of Computer Science and Engineering students at Sogang University working on this project as part of the 2026-2 Capstone Design course.

**Track:** AI Healthcare  
**Project:** 흉부 X-ray 다중 질환 탐지 시스템 (CXR-CAD) 개발  
**English Title:** Chest X-ray Multi-Disease Detection System (CXR-CAD)

### Members and contributions

<!-- TODO: each member confirms or rewrites their own line before submission. -->

| Member | GitHub | Contribution |
| --- | --- | --- |
| Ha Anna Maria (Team Leader) | [ha-anna](https://github.com/ha-anna) | Product owner and project manager: planned and organised tasks, and reviewed pull requests; project setup and GitHub workflow; Dev Container and Docker; FastAPI service and ensemble inference; Streamlit dashboard and viewer redesign; disease-specific Grad-CAM; deployment to Render and the Hostinger VPS with HTTPS and CI/CD; security hardening, performance work and benchmarks; API and dashboard documentation |
| Maksutova Aibike | [bimoonity](https://github.com/bimoonity) | NIH ChestX-ray14 dataset research and documentation; image preprocessing guide and figures; dashboard redesign and its documentation; presentation preparation |
| Zaripov Damir | [dkapro](https://github.com/dkapro) | Project dependencies and first Dockerfile; data preprocessing; model training on Colab; model testing and evaluation; data preparation, training, evaluation, Grad-CAM analysis and prediction pipeline in the repository; research on a repeatable evaluation pipeline |
| Mukhiddinova Malika | [likamuradovna](https://github.com/likamuradovna) | First `/health` and `/predict` endpoints with upload checks; audit of the capstone requirements; Korean translation of the dashboard documentation; presentation preparation and presenting |
| Sadullaeva Madina | [madina1727](https://github.com/madina1727) | Repository structure; pytest tests for preprocessing, label encoding and API schemas; API error tests and real-model check; PDF report, DICOM upload and viewer zoom controls; Docker guide in the README; presentation preparation; meeting notes |

## Dev Container setup

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and make sure it is running.
2. Install [VS Code](https://code.visualstudio.com/) and the **Dev Containers** extension.
3. Clone the repository and open the folder in VS Code.
4. Press `F1` and select **Dev Containers: Reopen in Container**.
5. Wait for the first build to finish. Python and all dependencies are then available in the container.

## Deployment

VisionX deploys the dashboard and inference API separately:

- **Streamlit dashboard on Render:** [Dashboard deployment guide](docs/dashboard/deployment.md).
- **FastAPI inference service on a VPS:** [API deployment guide](docs/api/deployment.md).
- **Model bundles hosted on Hugging Face:** [Model management guide](docs/api/model-management.md).

The dashboard connects to the API through its `API_URL` environment variable. See the [deployment overview](docs/deployment.md) for deployment order and verification.

Running the API locally requires a compatible model bundle. To develop the dashboard against an existing API, set `API_URL` before running `make dashboard`. To run both locally, see [Run with Docker](#run-with-docker).
