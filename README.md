# VisionX_CXR-CAD

Multi-label chest X-ray disease detection using NIH ChestX-ray14, DenseNet-121, EfficientNet-B0, Grad-CAM, FastAPI, and Streamlit.

> **Educational project, not for diagnosis.** VisionX is a student capstone prototype. Its scores are measured against the NIH ChestX-ray14 labels, which were extracted automatically from radiology reports and contain errors. They are not clinical performance figures, and the final diagnosis must be made by a medical professional.

**Try it:** [VisionX dashboard](https://visionx-viewer.onrender.com/) · [API status page](https://api.visionx.haanna.com/) · [API reference (Swagger UI)](https://api.visionx.haanna.com/docs)

Upload a PNG, JPEG or DICOM chest X-ray. VisionX scores 14 findings, flags the ones above their cutoff, shows a Grad-CAM heatmap for any finding, and exports a Korean or English PDF report. Every requirement of the project brief is mapped to where it is met in the [requirements checklist](docs/requirements-checklist.md).

## Results

All figures below are on the fixed NIH test set: 16,724 images from 4,621 patients that were never used for training, tuning or calibration. AUROC and AUPRC are averaged over the 14 findings.

Items marked **Pending** are produced by the training and evaluation code in [`src/`](src/) and [the Colab notebook](notebooks/cxr_cad_colab.ipynb), and are filled in after the final evaluation run.

### Targets

| Requirement | Target | Result |
| --- | --- | --- |
| Mean AUROC | ≥ 0.80 | **0.8478** (ensemble) |
| Calibration error (mean ECE) | ≤ 0.10 after temperature scaling | **0.0428** (0.0854 before scaling) |
| Inference time per image | ≤ 500 ms | **353 ms** server median for scores (p95 376 ms); 475 ms median end to end over HTTPS |
| Subgroup gaps (sex, age, view) | Analyse causes of gaps ≥ 10% | <!-- TODO: confirm from the evaluation run --> Largest gap 0.019 AUROC (age 60+); no gap reaches 10% |
| External validation | CheXpert or PadChest | CheXpert, 7 shared findings: 0.8536 vs 0.8589 on NIH |

The inference target is met by the scores. `/predict` also returns a Top-1 heatmap by default, which takes 658 ms on the server; the dashboard therefore asks for scores first (`include_heatmap=false`) and requests heatmaps separately. Timings come from 30 requests per mode against the production server; see the [benchmark report](docs/performance/2026-12-05_03-03-33_43cb2c5.md).

### Model comparison

| Model | Mean AUROC | Mean AUPRC |
| --- | --- | --- |
| DenseNet-121, five fold models evaluated one by one (average) | 0.8330 | 0.2549 |
| DenseNet-121, predictions of the five fold models combined | 0.8455 | 0.2719 |
| **VisionX ensemble: 5 DenseNet-121 + 5 EfficientNet-B0, soft voting, flip TTA** | **0.8478** | **0.2767** |

Combining the five DenseNet folds gives the largest gain (+0.0125 AUROC over a single model); adding EfficientNet-B0 adds a further 0.0023. **Pending:** EfficientNet-B0 on its own, and the ensemble with and without test-time augmentation (TTA).

Five-fold cross-validation (validation AUROC, mean ± std): <!-- TODO: confirm from the evaluation run --> DenseNet-121 0.832 ± 0.003, EfficientNet-B0 0.827 ± 0.003. **Pending:** the table for each fold.

**Pending:** AUROC and AUPRC for each of the 14 findings. <!-- TODO: confirm from the evaluation run --> Strongest: Hernia 0.939, Emphysema 0.936, Cardiomegaly 0.921. Weakest: Infiltration 0.703, Nodule 0.767, Pneumonia 0.771.

### Data preparation

- **Dataset:** NIH ChestX-ray14, 112,120 images from 30,805 patients. 14 findings are multi-hot encoded; "No Finding" is a row with all 14 labels at 0.
- **Quality filter:** images that are too dark, too bright or too flat (mean brightness outside 20–235, or standard deviation below 10) are removed. 5 images were removed, leaving 112,115.
- **Split:** by patient, 85% train and 15% fixed test, then 5-fold GroupKFold inside train. An automatic check confirms that no patient appears in two sets.
- **Preprocessing:** CLAHE (clip limit 2.0, 8 × 8 tiles), resize to 224 × 224, ImageNet normalisation. DICOM files are read with pydicom, and patient identifiers are removed before anything else happens.
- **Pending:** the prevalence table, the co-occurrence heatmap, and the CLAHE before/after visibility comparison.

### Training and focal loss

DenseNet-121 (ImageNet weights) with a 14-output sigmoid head, a hand-written focal loss with class weights from prevalence, AdamW with cosine annealing, and early stopping on validation AUROC (patience 5). EfficientNet-B0 is trained the same way.

| Focal loss γ | Mean AUROC | Mean AUPRC | ECE | Reading |
| --- | --- | --- | --- | --- |
| 0 (class-weighted BCE) | Pending | Pending | Pending | Pending |
| 1 | Pending | Pending | Pending | Pending |
| 2 | Pending | Pending | Pending | Pending |

γ = 0 was chosen because it gave the highest validation AUROC. **Pending:** the values above and the explanation of why down-weighting easy examples did not help here.

### Operating points

Each finding has three cutoffs, chosen on out-of-fold validation predictions, never on the test set:

| Criterion | Use | Why |
| --- | --- | --- |
| Youden's J (maximum sensitivity + specificity − 1) | Default in the viewer | Balanced trade-off for a reading aid |
| Sensitivity 90% | Screening, such as routine check-ups | Missing a disease costs more than a follow-up test; more false positives are accepted |
| Specificity 90% | Confirming a suspected finding | Avoids unnecessary tests and patient anxiety; some positives may be missed |

**Pending:** cutoffs, sensitivity, specificity, PPV and NPV per finding, and specificity at 90% sensitivity and sensitivity at 90% specificity.

### Calibration

Temperature scaling, fitted separately for each finding on out-of-fold predictions, lowered the mean expected calibration error (ECE) from 0.0854 to 0.0428. The maximum calibration error (MCE) increased, so the improvement is on average rather than in every score range. **Pending:** the reliability diagram.

### Subgroups

The test set is compared by sex (male, female), age (0–39, 40–59, 60+) and view (PA, AP). <!-- TODO: confirm from the evaluation run --> The largest gap is 0.019 mean AUROC (age 60+), below the 10% that would require a cause analysis. **Pending:** the table for each subgroup.

### External validation and domain shift

On 202 frontal images from the CheXpert validation set, the ensemble scored 0.8536 mean AUROC on the 7 findings both datasets share, against 0.8589 on NIH for the same findings: a drop of 0.0053. The sample is small, so results for individual findings are not reliable.

Sources of domain shift between the two datasets:

1. **Hospital and equipment:** NIH images come from the NIH Clinical Center; CheXpert comes from Stanford Hospital, with different scanners and acquisition settings.
2. **Labels:** NIH labels were extracted automatically from reports; CheXpert uses its own report labeller, which marks uncertain findings (ignored here), and <!-- TODO: confirm --> its validation set was labelled by radiologists.
3. **Patients and views:** the two hospitals see different patient groups, and the share of AP images, typically taken of patients too ill to stand, differs.
4. **Image processing:** the datasets differ in resolution, file format and contrast processing, which the model only sees after resizing to 224 × 224.

**Pending:** a larger CheXpert run, and the gap for each finding.

### Grad-CAM and error analysis

Heatmaps use Grad-CAM on the last convolution layer of DenseNet-121, averaged over the five folds. EfficientNet-B0 is not included in the heatmap. The scores use flip TTA, but the heatmaps are computed on the original image only, so the left/right position of findings such as Cardiomegaly is not mixed with the flipped view.

In an earlier check of 100 cases with a single-fold heatmap, 19 had more than half of their strongest activation outside the lung region, estimated with an automatic lung segmentation.

**Pending:**

- The same check with the five-fold heatmap, with each outside case labelled as bone, medical device, text/marker or background, and a judgement on shortcut learning.
- At least 5 false positives and 5 false negatives, each with its Grad-CAM, marked as a model error or a likely label error.
- Common patterns in the errors, and ways to improve.

## Run with Docker

The API image downloads the trained ensemble from the team's private Hugging Face repository while it builds. You need a Hugging Face read token with access to it and the release values `HF_REPO_ID`, `HF_REVISION`, `MODEL_ARCHIVE_NAME` and `MODEL_ARCHIVE_SHA256`; ask the team leader for both. Never commit the token.

1. Start Docker. From the repository root, save the token in a file that Git ignores, and set the release values:

   ```bash
   printf '%s' 'hf_your_token' > hf_token
   export HF_REPO_ID=... HF_REVISION=... MODEL_ARCHIVE_NAME=... MODEL_ARCHIVE_SHA256=...
   export MODEL_BUNDLE_DIR=/workspace/models/2026_11_23_ensemble
   ```

2. Build the API and dashboard images:

   ```bash
   docker build --target production --secret id=hf_token,src=hf_token \
     --build-arg HF_REPO_ID --build-arg HF_REVISION --build-arg MODEL_ARCHIVE_NAME \
     --build-arg MODEL_ARCHIVE_SHA256 --build-arg MODEL_BUNDLE_DIR \
     -t visionx-api .
   docker build -f Dockerfile.streamlit -t visionx-dashboard .
   ```

3. Start both on a shared network:

   ```bash
   docker network create visionx
   docker run -d --name visionx-api --network visionx -p 127.0.0.1:8000:8000 visionx-api
   docker run -d --name visionx-dashboard --network visionx -p 127.0.0.1:8501:8501 \
     -e API_URL=http://visionx-api:8000 visionx-dashboard \
     python -m streamlit run src/dashboard/app.py --server.address=0.0.0.0 --server.port=8501
   ```

4. Check the API: `curl http://localhost:8000/health` reports `"model_loaded": true` once the ten models are loaded, which takes about a minute. Then open http://localhost:8501 for the dashboard and http://localhost:8000/docs for the Swagger UI.

5. Try a prediction from the command line:

   ```bash
   curl -F "file=@samples/sample-xray.dcm" "http://localhost:8000/predict?include_heatmap=false"
   ```

6. Stop everything:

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
notebooks/      Colab notebook that runs the training and evaluation pipeline
scripts/        model download, benchmark, sample DICOM and smoke-check scripts
samples/        synthetic DICOM sample with fake patient details
deploy/         production Compose file for the VPS
docs/           project, API, dashboard and workflow documentation
data/           local datasets — ignored by Git
models/         local weights and checkpoints — ignored by Git
```

Datasets, model weights (`*.pt`, `*.pth`, `*.ckpt`, `*.onnx`), and generated outputs (`outputs/`, `predictions/`, `gradcam_outputs/`, `runs/`, `wandb/`) are excluded by `.gitignore`. Never commit patient data.

## Documentation

| Guide | Contents |
| --- | --- |
| [Documentation index](docs/README.md) | Overview of the project guides |
| [Requirements checklist](docs/requirements-checklist.md) | Each project requirement and where it is met |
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
