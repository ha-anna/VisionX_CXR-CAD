[English](README.md) | [한국어](README.ko.md)

# VisionX_CXR-CAD

Multi-label chest X-ray disease detection using NIH ChestX-ray14, DenseNet-121, EfficientNet-B0, Grad-CAM, FastAPI, and Streamlit.

> **Educational project, not for diagnosis.** VisionX is a student capstone prototype. Its scores are measured against the NIH ChestX-ray14 labels, which were extracted automatically from radiology reports and contain errors. They are not clinical performance figures, and the final diagnosis must be made by a medical professional.

**Try it:** [VisionX dashboard](https://visionx-viewer.onrender.com/) · [API status page](https://api.visionx.haanna.com/) · [API reference (Swagger UI)](https://api.visionx.haanna.com/docs)

![The VisionX viewer: an X-ray in split view with the Grad-CAM heatmap for Effusion, the 14 findings with scores and cutoffs, flagged findings and the PDF report button](docs/images/dashboard.png)

Upload a PNG, JPEG or DICOM chest X-ray. VisionX scores 14 findings, flags the ones that reach their cutoff, shows a Grad-CAM heatmap for any finding, and exports a Korean or English PDF report. Every requirement of the project brief is mapped to where it is met in the [requirements checklist](docs/requirements-checklist.md).

A Korean version of this README is available: [README.ko.md](README.ko.md).

## Contents

- [How it works](#how-it-works)
- [Results](#results): [targets](#targets), [models](#model-comparison), [by finding](#performance-by-finding), [data](#data-preparation), [focal loss](#training-and-focal-loss), [operating points](#operating-points), [calibration](#calibration), [subgroups](#subgroups), [external validation](#external-validation-and-domain-shift), [Grad-CAM and errors](#grad-cam-and-error-analysis)
- [Run with Docker](#run-with-docker)
- [API](#api)
- [Reproduce training and evaluation](#reproduce-training-and-evaluation)
- [Limitations and future work](#limitations-and-future-work)
- [Project structure](#project-structure)
- [Development](#development)
- [Documentation](#documentation)
- [Team](#team)
- [Acknowledgements and license](#acknowledgements-and-license)

## How it works

```mermaid
flowchart LR
    U["Browser"] --> D["Streamlit dashboard<br/>(Render)"]
    D -- "HTTPS: /predict, /gradcam" --> P["Caddy<br/>(HTTPS proxy)"]
    P --> A["FastAPI service<br/>(Docker on a VPS)"]
    A --> M["Ensemble<br/>5 DenseNet-121 + 5 EfficientNet-B0"]
    H[("Hugging Face<br/>model bundle")] -. "downloaded and checksum-verified<br/>when the image is built" .-> A
```

1. **Upload:** the dashboard sends the X-ray to the API. It never loads the model itself: its image does not even contain PyTorch.
2. **Prepare:** the API reads PNG, JPEG or DICOM. For DICOM it removes patient identifiers first. It then applies CLAHE, resizes to 224 × 224 and normalises the image.
3. **Score:** ten models score the image and its horizontal flip, and their probabilities are averaged (soft voting). Each finding's score is then calibrated with its own temperature and compared with its own cutoff.
4. **Explain:** for a selected finding, `/gradcam` averages Grad-CAM over the five DenseNet-121 models. The dashboard asks for scores first and heatmaps afterwards, so results appear quickly.

Every merge to `main` deploys the API through GitHub Actions: tests and type checks, an image build, a check that the new image reproduces the recorded scores of a sample X-ray, a health check, and automatic rollback on failure. See the [API](docs/api/README.md) and [dashboard](docs/dashboard/README.md) documentation for details.

## Results

All results are on the fixed NIH ChestX-ray14 test set: 16,724 images from 4,621 patients, never used for training, tuning or calibration. AUROC and AUPRC are averaged over the 14 findings. The full tables and figures are in the [model evaluation results](docs/model-evaluation-results.md), and the source files in [`docs/results/`](docs/results/).

### Targets

| Requirement | Target | Result | Source |
| --- | --- | --- | --- |
| Mean AUROC | ≥ 0.80 | **0.8478** (ensemble) | [Model comparison](docs/model-evaluation-results.md#model-comparison) |
| Calibration error (mean ECE) | ≤ 0.10 after temperature scaling | **0.0428** (0.0854 before scaling) | [Calibration](docs/model-evaluation-results.md#calibration) |
| Inference time per image | ≤ 500 ms | **353 ms** server median for scores (p95 376 ms), 475 ms median end to end over HTTPS | [Benchmark](docs/performance/2026-12-05_03-03-33_43cb2c5.md) |
| Subgroup gaps (sex, age, view) | Analyse causes of gaps ≥ 0.10 AUROC | Largest mean gap 0.025; 4 single-finding gaps reach 10% and are analysed | [Subgroups](docs/model-evaluation-results.md#subgroups) |
| External validation | CheXpert or PadChest | CheXpert, 7 shared findings: 0.8536 vs 0.8589 on NIH | [External validation](docs/model-evaluation-results.md#external-validation) |

The 500 ms target is met for scores. `/predict` also returns a Top-1 heatmap by default, which takes 658 ms on the server, so the dashboard asks for scores first (`include_heatmap=false`) and requests heatmaps separately. Timings come from 30 requests per mode against the production server.

### Model comparison

| Model | Without TTA | With flip TTA |
| --- | --- | --- |
| DenseNet-121, single checkpoint (mean of 5) | 0.8299 | 0.8330 |
| EfficientNet-B0, single checkpoint (mean of 5) | 0.8253 | 0.8282 |
| DenseNet-121, 5 checkpoints averaged | 0.8446 | 0.8455 |
| EfficientNet-B0, 5 checkpoints averaged | 0.8411 | 0.8420 |
| **VisionX ensemble: 5 DenseNet-121 + 5 EfficientNet-B0, soft voting** | 0.8475 | **0.8478** |

Mean test AUROC. The ensemble is 0.0148 above a single DenseNet-121 checkpoint; most of the gain comes from averaging the five folds. Flip TTA adds about 0.003 to a single checkpoint but only 0.0003 to the ensemble. Five-fold cross-validation gives a validation AUROC of 0.8322 ± 0.0031 for DenseNet-121 and 0.8274 ± 0.0027 for EfficientNet-B0. By finding, test AUROC ranges from 0.703 (Infiltration) to 0.939 (Hernia).

A controlled experiment on one fold ([notebook](notebooks/2026-12-05_resolution_clahe_experiments.ipynb)) found that removing CLAHE makes no measurable difference, and that training at 320 × 320 raises validation AUROC by 0.0052 (95% CI +0.0007 to +0.0103), mostly for small findings such as nodules, at 39% more CPU time per model. See [the experiment](docs/model-evaluation-results.md#resolution-and-clahe-experiment).

### Performance by finding

Ensemble on the test set. ECE is after temperature scaling; sources: [`per_class_metrics.csv`](docs/results/per_class_metrics.csv), [`calibration_per_class.csv`](docs/results/calibration_per_class.csv).

| Finding | Test positives | AUROC | AUPRC | ECE after scaling |
| --- | --- | --- | --- | --- |
| Hernia | 43 | 0.939 | 0.365 | 0.002 |
| Emphysema | 417 | 0.935 | 0.398 | 0.017 |
| Cardiomegaly | 426 | 0.921 | 0.292 | 0.039 |
| Edema | 333 | 0.902 | 0.181 | 0.053 |
| Effusion | 1,935 | 0.890 | 0.536 | 0.107 |
| Pneumothorax | 810 | 0.886 | 0.347 | 0.047 |
| Mass | 835 | 0.857 | 0.339 | 0.037 |
| Fibrosis | 281 | 0.833 | 0.123 | 0.011 |
| Consolidation | 692 | 0.829 | 0.174 | 0.036 |
| Pleural_Thickening | 497 | 0.823 | 0.151 | 0.040 |
| Atelectasis | 1,691 | 0.814 | 0.350 | 0.063 |
| Pneumonia | 220 | 0.771 | 0.047 | 0.017 |
| Nodule | 930 | 0.767 | 0.233 | 0.016 |
| Infiltration | 2,941 | 0.703 | 0.337 | 0.112 |
| **Mean** | | **0.848** | **0.277** | **0.043** |

AUPRC depends on how common a finding is, so it is low for rare findings such as Pneumonia (1.3% of test images) even when AUROC is reasonable. Infiltration, the most common and the noisiest NIH label, has the lowest AUROC.

### Data preparation

- **Dataset:** NIH ChestX-ray14, 112,120 images from 30,805 patients. The 14 findings are multi-hot encoded; "No Finding" is a row with all 14 labels at 0.
- **Quality filter:** removes images that are too dark, too bright or too flat. It removed 5 images, all for low contrast, leaving 112,115.
- **Split:** by patient, 85% train and 15% fixed test, then 5-fold GroupKFold inside train. A [leakage check](docs/results/leakage_check.txt) confirms that no patient is in two sets.
- **Preprocessing:** CLAHE (clip limit 2.0, 8 × 8 tiles), resize to 224 × 224, ImageNet normalisation.
- **Prevalence:** from 17.7% (Infiltration) to 0.2% (Hernia); 53.8% of images have no finding. The loss weights each finding by the square root of its negative-to-positive ratio, so rare findings count more without Hernia (ratio 517) dominating.

The [prevalence table, co-occurrence heatmap and CLAHE visibility comparison](docs/model-evaluation-results.md#data-preparation) are in the evaluation results.

### Training and focal loss

DenseNet-121 (ImageNet weights) with a 14-output sigmoid head, a hand-written focal loss with class weights, AdamW with cosine annealing, and early stopping on validation AUROC (patience 5). EfficientNet-B0 is trained the same way.

| Focal loss γ | Mean AUROC | Mean AUPRC | ECE | Reading |
| --- | --- | --- | --- | --- |
| **0 (class-weighted BCE)** | **0.8313** | **0.2669** | **0.084** | Best on all three; chosen |
| 1 | 0.8307 | 0.2666 | 0.152 | Same ranking, calibration much worse |
| 2 | 0.8249 | 0.2511 | 0.215 | Ranking and calibration both worse |

Validation results of DenseNet-121 on fold 0. Focal loss did not help: the class weights already handle the imbalance, and many of the "hard" examples it emphasises are NIH label errors. See the [γ experiment](docs/model-evaluation-results.md#focal-loss-γ-experiment).

### Operating points

Each finding has three cutoffs, chosen on out-of-fold predictions, never on the test set:

| Criterion | Use | Mean sensitivity | Mean specificity | Mean PPV | Mean NPV |
| --- | --- | --- | --- | --- | --- |
| Youden's J | Default in the viewer: a balanced reading aid | 0.771 | 0.777 | 0.142 | 0.979 |
| Sensitivity 90% | Screening: missing a disease costs more than a follow-up test | 0.917 | 0.543 | 0.098 | 0.989 |
| Specificity 90% | Confirming a suspected finding: fewer unnecessary tests | 0.584 | 0.903 | 0.208 | 0.971 |

For screening, an image below the cutoff is negative 98.9% of the time, at the cost of flagging about half of the negative images. For confirmation, PPV roughly doubles, but a negative result should not rule a finding out. PPV stays low for rare findings at every cutoff. See the [operating points for each finding](docs/model-evaluation-results.md#operating-points-for-screening-and-confirmation).

The viewer's **Cutoffs** card switches between the three: **High sensitivity**, **Balanced** (the default) and **High specificity**, the names commercial CAD software and FDA submissions use for operating points. Flags are recomputed from the same scores, with no new request, and the PDF report names the operating point used. On the test set, the three flag on average 6.7, 3.5 and 1.7 of the 14 findings per image; only 9.8%, 14.7% and 22.1% of those flags match the NIH label, because 54% of images have no finding at all.

### Calibration

Temperature scaling, fitted per finding on out-of-fold predictions, lowered the mean expected calibration error (ECE) from 0.0854 to 0.0428, and lowered it for all 14 findings. The maximum calibration error rose, because the few highest-score bins still overestimate. See the [reliability diagram](docs/results/reliability_diagram.png).

### Subgroups

| Factor | Groups (mean AUROC) | Largest gap |
| --- | --- | --- |
| Sex | Male 0.8552 · Female 0.8392 | 0.016 |
| Age | 0–39 0.8529 · 40–59 0.8405 · 60+ 0.8160 | 0.025 |
| View | PA 0.8292 · AP 0.8271 | 0.002 |

Age and view means use the 13 findings every group shares; sex means use all 14. No mean gap comes close to 0.10 AUROC. By finding, four gaps reach 10% (Infiltration by view, Fibrosis by sex and age, Pneumonia by age); few positive images per group is the most likely cause. See the [subgroup analysis](docs/model-evaluation-results.md#subgroups).

### External validation and domain shift

On 202 frontal images of the CheXpert validation set, the ensemble scored 0.8536 mean AUROC on the 7 shared findings, against 0.8589 on NIH. The mean barely drops, but individual findings move in both directions (Cardiomegaly −0.067, Consolidation +0.089), and the NIH calibration does not transfer (ECE 0.119 → 0.132 with the NIH temperatures). Causes of the shift:

1. **Hospital and equipment:** NIH Clinical Center vs Stanford Hospital, with different scanners and acquisition settings.
2. **Labels:** NIH labels were mined from reports; each CheXpert validation label is the majority vote of three board-certified radiologists ([CheXpert paper](https://arxiv.org/abs/1901.07031)).
3. **Patients:** the CheXpert images come from much sicker patients: Cardiomegaly is 13 times and Edema 10 times as common. AUROC does not depend on prevalence, but calibrated scores and PPV do.
4. **Image processing:** resolution, format and contrast differ, though after resizing to 224 × 224 brightness and contrast are almost the same.

See the [external validation results](docs/model-evaluation-results.md#external-validation).

### Grad-CAM and error analysis

Heatmaps are Grad-CAM on DenseNet-121's last convolutional feature map (all 1,024 channels its classifier pools), averaged over the five folds, computed on the original image only, so flip TTA does not mix up left and right. The error cases and outside-the-lungs results below were made with an earlier heatmap that used only the last convolution (32 of the 1,024 channels); they are being re-run with the current heatmap (#163).

- **Error cases:** the six most confident false positives and false negatives, at the Youden's J cutoff:

  | Case | Finding | Score | NIH label | Heatmap | Reading |
  | --- | --- | --- | --- | --- | --- |
  | FP-1, FP-2 | Hernia | 0.99 | Nodule; No Finding | Behind the heart, on two images of one patient | Likely label error: a hiatal hernia appears to be there |
  | FP-3 | Emphysema | 0.99 | No Finding | Right lung and chest wall | Report wording: air in the chest wall (subcutaneous emphysema) |
  | FP-4 | Emphysema | 0.99 | No Finding | Upper lungs, over lines and wires | Possible shortcut on an intensive-care image |
  | FP-5, FP-6 | Cardiomegaly | 1.00 | No Finding | Heart | Likely label error: the heart appears enlarged |
  | FN-1 to FN-6 | Infiltration, Effusion, Atelectasis (2 each) | 0.0002–0.016 | Positive | Image border and shoulders: noise, as at any near-zero score | Lungs appear clear: likely label errors, or too subtle at 224 px |

  ![Grad-CAM of the six most confident false positives](docs/results/error_cases_fp.png)

- **Activation outside the lungs:** on 100 flagged test images, 19 heatmaps are mostly outside an automatic lung mask. 12 of them point at the upper abdomen, the image border, a bone or a device, which suggests shortcuts, but they come mostly with weak flags (half score 0.05 or less). The other 7 point at plausible places such as the pleura.
- **Emphysema** seems to react to air in the chest wall as well as in the lung.

These readings are not a radiologist's. See the [error cases](docs/model-evaluation-results.md#error-cases) and [activation outside the lungs](docs/model-evaluation-results.md#activation-outside-the-lungs); both can be repeated with the [re-run notebook](notebooks/2026-12-06_gradcam_rerun.ipynb).

## Run with Docker

The API image downloads the trained ensemble from the team's public Hugging Face repository, [visionx-cxr-cad/visionx-ensemble](https://huggingface.co/visionx-cxr-cad/visionx-ensemble), while it builds. No account or token is needed: the Dockerfile pins the deployed release (a fixed commit and the archive's SHA-256), so every build gets the same model.

These steps were last checked on December 6, 2026, on a Mac with Docker Desktop. Run them in a terminal on your computer, not inside the Dev Container.

1. Start Docker. If the development setup is running, stop it so ports 8000 and 8501 are free: `docker compose down`.

2. Build the API and dashboard images. The API build downloads PyTorch and the model and checks the archive's SHA-256; the first build takes several minutes, and the image is about 5 GB.

   ```bash
   docker build --target production -t visionx-api .
   docker build -f Dockerfile.streamlit -t visionx-dashboard .
   ```

3. Start both on a shared network. If containers with these names exist from an earlier run, remove them first with `docker rm -f visionx-api visionx-dashboard`.

   ```bash
   docker network create visionx
   docker run -d --name visionx-api --network visionx -p 127.0.0.1:8000:8000 visionx-api
   docker run -d --name visionx-dashboard --network visionx -p 127.0.0.1:8501:8501 \
     -e API_URL=http://visionx-api:8000 visionx-dashboard \
     python -m streamlit run src/dashboard/app.py --server.address=0.0.0.0 --server.port=8501
   ```

4. Check the API. Once the ten models are loaded and the warm-up prediction has passed, `/health` reports:

   ```bash
   curl -s http://localhost:8000/health
   # {"status":"ok","model_loaded":true,"mode":"ensemble","model_version":"2026_11_23_ensemble"}
   ```

   Then open http://localhost:8501 for the dashboard and http://localhost:8000/docs for the Swagger UI.

5. Try a prediction from the command line. For the synthetic DICOM sample, the top finding is Effusion with a score of about 0.85, above its cutoff of 0.31:

   ```bash
   curl -s -F "file=@samples/sample-xray.dcm" "http://localhost:8000/predict?include_heatmap=false"
   ```

6. Stop everything:

   ```bash
   docker rm -f visionx-dashboard visionx-api && docker network rm visionx
   ```

For development, `make download-models` downloads the same bundle into `models/` (no token needed), and `make docker-up` starts the API and dashboard with the repository mounted (see [`compose.yaml`](compose.yaml)).

## API

| Method | Path | Returns |
| --- | --- | --- |
| GET | `/health` | Whether the model is loaded (a warm-up prediction runs at startup) |
| POST | `/predict` | Scores for the 14 findings, flagged findings, Top-1 finding, the cutoffs of all three operating points (`operating_point` chooses the one that flags; default Youden's J) and, by default, the Top-1 heatmap as Base64 PNG |
| POST | `/gradcam` | The heatmap for one finding, by upload or by the `image_id` from `/predict` |
| GET | `/docs` | Swagger UI, generated from the Pydantic schemas |

How the dashboard uses the API: scores first, then a heatmap for each finding the user selects, without uploading the X-ray again.

```mermaid
sequenceDiagram
    participant D as Dashboard
    participant A as FastAPI
    participant M as Ensemble
    D->>A: POST /predict?include_heatmap=false (X-ray file)
    A->>A: Check the file, read PNG/JPEG/DICOM, remove DICOM patient identifiers
    A->>M: Preprocess (CLAHE, 224 × 224), 10 models × 2 views (flip TTA)
    M-->>A: Average probabilities
    A->>A: Per-finding temperature scaling and cutoffs
    A-->>D: Scores, flagged findings, Top-1, cutoffs, image_id
    D->>A: POST /gradcam?disease=Effusion&image_id=…
    A->>M: Grad-CAM of the 5 DenseNet-121 models, averaged
    A-->>D: Heatmap layer (PNG, Base64)
```

`/predict` and `/gradcam` accept PNG, JPEG and uncompressed DICOM up to 10 MB. Invalid files get a 400, 413 or 415 with a reason. The response of `/predict?include_heatmap=false` for the [sample DICOM](samples/README.md), shortened:

```json
{
  "schema_version": "1.0",
  "model_version": "2026_11_23_ensemble",
  "scores": { "Atelectasis": 0.396, "Effusion": 0.853, "Mass": 0.190, "Consolidation": 0.132, "Cardiomegaly": 0.002 },
  "detected_diseases": [
    { "name": "Atelectasis", "score": 0.396 },
    { "name": "Effusion", "score": 0.853 },
    { "name": "Mass", "score": 0.190 },
    { "name": "Consolidation", "score": 0.132 }
  ],
  "top1": { "name": "Effusion", "score": 0.853, "detected": true },
  "heatmap_base64": null,
  "thresholds_applied": true,
  "cutoffs": { "Atelectasis": 0.166, "Effusion": 0.315, "Mass": 0.090, "Consolidation": 0.063, "Cardiomegaly": 0.047 }
}
```

The full response also has all 14 scores and cutoffs, `inference_time_ms` and an `image_id`. A finding is flagged when its score reaches its cutoff, so a low score can be flagged (Consolidation, 0.13) while a higher one is not. Requests are rate-limited per visitor. See the [API reference](docs/api/endpoints.md).

## Reproduce training and evaluation

The training and evaluation code is in [`src/`](src/), and [`notebooks/cxr_cad_colab.ipynb`](notebooks/cxr_cad_colab.ipynb) runs it end to end on a Google Colab GPU: data preparation, the focal-loss γ experiment, 5-fold cross-validation of both architectures, evaluation on the fixed test set, Grad-CAM analysis and external validation. The [notebook guide](notebooks/README.md) lists what to download, the two paths to set, and which output file feeds each part of the results above.

To score a single image outside the API with the checkpoints of a training run (`WORK_DIR` must contain `ckpt/` and `results/final_config.json`):

```bash
python -m src.models.predict --image samples/sample-xray.dcm --work-dir <WORK_DIR> --model-version 2026_11_23_ensemble
```

## Limitations and future work

**Limitations**

- **Labels:** every metric is measured against NIH labels mined from radiology reports. Many of the most confident errors look like label errors, so the numbers are not clinical performance.
- **Possible shortcuts:** 12 of 100 flagged images have heatmaps that point at the abdomen, the image border, a bone or a device, mostly for weak Fibrosis and Hernia flags.
- **Very low cutoffs:** Hernia's cutoff is 0.0013 and Fibrosis's 0.014, so near-zero scores can be flagged.
- **External validation** used 202 CheXpert images; results for individual findings are not reliable, and the NIH calibration does not transfer to another hospital.
- **Experiments** (γ, resolution, CLAHE) used one fold and one training run each.
- **Heatmaps** explain the five DenseNet-121 models only, not EfficientNet-B0, and were reviewed by students, not radiologists.

**Future work**

- Train at 320 × 320 for all folds, which helped small findings, then refit the temperatures and cutoffs and recheck the 500 ms target.
- Mask or crop the area outside the lungs during training to reduce shortcuts.
- Review the Hernia and Fibrosis cutoffs, and recalibrate before using the model on another hospital's images.
- Have a radiologist check a sample of labels and heatmaps.
- Bonus tasks not attempted: uncertainty estimation (Monte Carlo dropout), a Vision Transformer, and rejecting images that are not chest X-rays.

## Project structure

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

## Development

### Dev Container

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and make sure it is running.
2. Install [VS Code](https://code.visualstudio.com/) and the **Dev Containers** extension.
3. Clone the repository and open the folder in VS Code.
4. Press `F1` and select **Dev Containers: Reopen in Container**.
5. Wait for the first build to finish. Python and all dependencies are then available in the container.

### Commands

Run these from the repository root inside the Dev Container:

| Command | Purpose |
| --- | --- |
| `make help` | Show the command help |
| `make install` | Install dependencies from `requirements.txt` |
| `make download-models` | Download the production model bundle from Hugging Face into `models/` (defaults to the deployed release; values in `.env` override it) |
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

### Configuration

Settings are kept out of the code: deployment values and secrets in `.env` (template: [`.env.example`](.env.example)), API limits in [`src/api/config.py`](src/api/config.py), dashboard settings in [`src/dashboard/settings.py`](src/dashboard/settings.py), and training and evaluation settings in [`src/config.py`](src/config.py), whose paths can be set with environment variables. The model bundle carries its own preprocessing, temperatures and cutoffs in `inference_config.json`. See [API configuration](docs/api/configuration.md) and [dashboard configuration](docs/dashboard/configuration.md).

### Tests

More than 200 pytest tests cover preprocessing, multi-hot label encoding, the API response schemas and errors, DICOM handling, ensemble calibration and cutoffs, rate limits and the dashboard's API client. Every pull request runs them with Ruff and mypy in CI, and every deploy additionally checks that the real model reproduces the recorded scores of a sample X-ray.

### API performance benchmark

`make benchmark-api` measures the deployed API in two modes, with and without the Top-1 heatmap, and writes a dated report to [`docs/performance/`](docs/performance/). It needs `API_URL` and `BENCHMARK_COMMIT`; see the [benchmark guide](docs/performance/README.md) for options and how to read the timings.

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

### Deployment

VisionX deploys the dashboard and inference API separately:

- **Streamlit dashboard on Render:** [Dashboard deployment guide](docs/dashboard/deployment.md).
- **FastAPI inference service on a VPS:** [API deployment guide](docs/api/deployment.md).
- **Model bundles hosted on Hugging Face:** [Model management guide](docs/api/model-management.md).

The dashboard connects to the API through its `API_URL` environment variable. See the [deployment overview](docs/deployment.md) for deployment order and verification.

Running the API locally requires a compatible model bundle. To develop the dashboard against an existing API, set `API_URL` before running `make dashboard`. To run both locally, see [Run with Docker](#run-with-docker).

### Contributing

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
| Ha Anna Maria (Team Leader) | [ha-anna](https://github.com/ha-anna) | Product owner and project manager: planned and organised tasks and reviewed pull requests; project setup, GitHub workflow, Dev Container and Docker; FastAPI service and ensemble inference; Streamlit dashboard and implementation of the viewer redesign; disease-specific Grad-CAM; deployment to Render and the Hostinger VPS with HTTPS and CI/CD; test suite and CI, security hardening, performance work and benchmarks; final evaluation results and Grad-CAM error and shortcut analysis; README, requirements checklist and API and dashboard documentation; Korean translation style guide |
| Maksutova Aibike | [bimoonity](https://github.com/bimoonity) | NIH ChestX-ray14 dataset research and documentation; image preprocessing guide and figures; design of the dashboard redesign and its documentation; input resolution and CLAHE experiments on Colab (notebook and results); metric and score guide in the evaluation report; Grad-CAM localisation check on the NIH bounding boxes (notebook and report) and the viewer note for weak heatmaps; color-upload warning in the viewer; Korean translation of the model, dataset and evaluation documentation; presentation preparation |
| Zaripov Damir | [dkapro](https://github.com/dkapro) | Project dependencies and tooling configuration; Dev Container configuration and setup instructions (with Anna); data preprocessing; model training on Colab and the training notebook; midterm demo scripts; model testing and evaluation; data preparation, training, evaluation, Grad-CAM analysis and prediction pipeline in the repository; research on a repeatable evaluation pipeline |
| Mukhiddinova Malika | [likamuradovna](https://github.com/likamuradovna) | First `/health` and `/predict` endpoints with upload checks; audit of the capstone requirements and review of the requirements checklist; Korean translation of the dashboard documentation; presentation preparation and presenting |
| Sadullaeva Madina | [madina1727](https://github.com/madina1727) | Repository structure; pytest tests for preprocessing, label encoding and API schemas; API error tests and real-model check; PDF report, DICOM upload and viewer zoom controls; Docker guide in the README; presentation preparation; meeting notes |

## Acknowledgements and license

- **NIH ChestX-ray14:** X. Wang, Y. Peng, L. Lu, Z. Lu, M. Bagheri and R. M. Summers, "ChestX-ray8: Hospital-scale Chest X-ray Database and Benchmarks on Weakly-Supervised Classification and Localization of Common Thorax Diseases", CVPR 2017. Images and labels from the NIH Clinical Center.
- **CheXpert:** J. Irvin et al., "CheXpert: A Large Chest Radiograph Dataset with Uncertainty Labels and Expert Comparison", AAAI 2019. Used for external validation only.
- **Lung segmentation** for the Grad-CAM analysis: [TorchXRayVision](https://github.com/mlmed/torchxrayvision).
- **Pretrained weights:** DenseNet-121 and EfficientNet-B0 ImageNet weights from torchvision.

The code is released under the [MIT License](LICENSE). The datasets keep their own terms of use and are not stored in this repository. The only X-ray images here are the dashboard's sample image (with a DICOM copy that carries fake patient details) and the figures in `docs/results/` and `docs/images/`.

