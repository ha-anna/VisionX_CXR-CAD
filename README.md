# VisionX_CXR-CAD
Multi-label chest X-ray disease detection using NIH ChestX-ray14, DenseNet, EfficientNet, Grad-CAM, FastAPI, and Streamlit.

> **Educational project, not for diagnosis.** VisionX is a student capstone prototype. Its scores are based on NIH labels and must not be used for clinical decisions.

**Try it:**

| | Link |
| --- | --- |
| Web dashboard | https://visionx-viewer.onrender.com/ |
| API documentation | https://api.visionx.haanna.com/docs |
| API health check | https://api.visionx.haanna.com/health |

## Results

Trained on NIH ChestX-ray14 (112,115 images from 30,805 patients after quality filtering). Patients are split 85% / 15% into train and a fixed test set, with 5-fold patient-wise cross-validation inside train; no patient appears in more than one set. Focal Loss with gamma 0 (plain weighted BCE) was chosen by validation AUROC.

**Fixed test set** (16,724 images, 4,621 patients; 14 diseases, mean over diseases):

| Model | Mean AUROC | Mean AUPRC |
| --- | --- | --- |
| DenseNet-121, single fold | 0.830 ± 0.004 | 0.249 |
| DenseNet-121, 5-fold average | 0.845 | 0.270 |
| EfficientNet-B0, 5-fold average | 0.841 | 0.269 |
| **Ensemble (DenseNet-121 + EfficientNet-B0, 10 models) with flip TTA** | **0.848** | **0.277** |

| Check | Target | Result |
| --- | --- | --- |
| Mean AUROC | ≥ 0.80 | 0.848 |
| Calibration (mean ECE) | ≤ 0.10 | 0.085 raw → 0.043 after per-class temperature scaling |
| Subgroup gap (sex, age, view) | < 0.10 | largest gap 0.019 (age 60+) |
| 5-fold validation AUROC | | DenseNet-121 0.832 ± 0.003 · EfficientNet-B0 0.827 ± 0.003 |
| External check (CheXpert valid, 202 images, 7 shared diseases) | | 0.854 vs. 0.859 on NIH for the same diseases |

Best and weakest diseases on the test set: Hernia 0.939, Emphysema 0.936, Cardiomegaly 0.921 · Infiltration 0.703, Nodule 0.767, Pneumonia 0.771. In 81 of 100 checked cases the Grad-CAM peak falls inside the lungs. The deployed API returns calibrated scores and flags a finding when its score reaches that finding's cutoff (Youden J, chosen on out-of-fold validation predictions, never on the test set).

## Project Structure

```text
src/
  data/         dataset loading, patient-wise splits, preprocessing
  models/       DenseNet / EfficientNet architectures and training
  evaluation/   metrics and threshold selection
  xai/          Grad-CAM and other explainability methods
  api/          FastAPI inference service
  dashboard/    Streamlit dashboard
tests/          automated tests (mirror the src/ layout)
configs/        experiment and training configuration
notebooks/      exploration notebooks (clear outputs before committing)
scripts/        command-line entry points (download, train, evaluate)
docs/           project and workflow documentation
data/           local datasets — ignored by Git
models/         local weights and checkpoints — ignored by Git
```

Datasets, model weights (`*.pt`, `*.pth`, `*.ckpt`, `*.onnx`), and generated outputs (`outputs/`, `predictions/`, `gradcam_outputs/`, `runs/`, `wandb/`) are excluded by `.gitignore`. Never commit patient data.

## Run with Docker

The project has two images:

| Image | Dockerfile | Contains the models? |
| --- | --- | --- |
| API (FastAPI) | `Dockerfile` | Yes. The build downloads the ensemble from the team's private Hugging Face repository, so it needs a Hugging Face token. |
| Dashboard (Streamlit) | `Dockerfile.streamlit` | No. Anyone can build it. |

Choose option A unless you have the Hugging Face token. Start Docker Desktop first and run every command from the repository root.

### Option A: local model folder, no token

You need an extracted model bundle: a folder with `inference_config.json` and a `models/` folder of checkpoints (ask the team leader). Put it at `models/2026_11_23_ensemble/`. Git ignores `models/`.

1. Build the dashboard image. It has every Python package, so it can run the API too.

   ```bash
   docker build -f Dockerfile.streamlit \
     --build-arg TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu \
     -t visionx-dashboard .
   ```

2. Start the API with the model folder mounted, then the dashboard:

   ```bash
   docker network create visionx
   docker run -d --name visionx-api --network visionx -p 127.0.0.1:8000:8000 \
     -v "$PWD/models:/workspace/models:ro" \
     -e MODEL_BUNDLE_DIR=/workspace/models/2026_11_23_ensemble \
     visionx-dashboard python -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000
   docker run -d --name visionx-dashboard --network visionx -p 127.0.0.1:8501:8501 \
     -e API_URL=http://visionx-api:8000 \
     visionx-dashboard python -m streamlit run src/dashboard/app.py \
     --server.address=0.0.0.0 --server.port=8501
   ```

3. Open http://localhost:8501. The API answers at http://localhost:8000/health once the 10 models load (up to a minute).

4. Stop everything:

   ```bash
   docker rm -f visionx-dashboard visionx-api && docker network rm visionx
   ```

### Option B: the API image used in production

This builds the same API image the server runs. You need a Hugging Face read token for the model repository and the release values `HF_REPO_ID`, `HF_REVISION`, `MODEL_ARCHIVE_NAME`, `MODEL_ARCHIVE_SHA256` and `MODEL_BUNDLE_DIR` (ask the team leader; `MODEL_BUNDLE_DIR` must start with `/workspace/models/`). Never commit the token.

1. Save the token in a file Git ignores, and set the release values:

   ```bash
   printf '%s' 'hf_your_token' > hf_token
   export HF_REPO_ID=... HF_REVISION=... MODEL_ARCHIVE_NAME=... \
     MODEL_ARCHIVE_SHA256=... MODEL_BUNDLE_DIR=/workspace/models/...
   ```

2. Build the API image. The build stops if the download or the checksum fails.

   ```bash
   docker build --secret id=hf_token,src=hf_token \
     --build-arg HF_REPO_ID --build-arg HF_REVISION --build-arg MODEL_ARCHIVE_NAME \
     --build-arg MODEL_ARCHIVE_SHA256 --build-arg MODEL_BUNDLE_DIR \
     -t visionx-api .
   ```

3. Run it. The image already knows where its models are and starts the API by itself.

   ```bash
   docker network create visionx
   docker run -d --name visionx-api --network visionx -p 127.0.0.1:8000:8000 visionx-api
   ```

   Then start the dashboard as in option A, step 2 (the second `docker run`), after building its image in option A, step 1.

### Docker Compose

`deploy/compose.prod.yaml` defines the production API and Caddy services. The root `compose.yaml` includes a local dashboard service, but its model build arguments, build secret, and model mount still need to be aligned.

The `make docker-*` commands use the root `compose.yaml`. It currently requires `API_DOMAIN`, and both application services build the API Dockerfile. Use the explicit local Docker commands above until the Compose configuration is updated.

### Without Docker

Put the model folder under `models/`, set `MODEL_BUNDLE_DIR=models/2026_11_23_ensemble` in `.env` (copy `.env.example`), and run `make api` and `make dashboard` in two terminals.
## Documentation

| Guide | Contents |
| --- | --- |
| [Documentation index](docs/README.md) | Overview of the project guides |
| [API](docs/api/README.md) | Architecture, endpoints, model management, configuration, security, and operations |
| [Streamlit dashboard](docs/dashboard/README.md) | Architecture, user workflow, local development, configuration, and troubleshooting |
| [Deployment overview](docs/deployment.md) | API and dashboard hosting and deployment |
| [Dataset](docs/dataset/nih-chestxray14.md) | NIH ChestX-ray14 dataset documentation |
| [GitHub workflow](docs/github-workflow/README.md) | Contribution and collaboration conventions |

## Development commands

Run these from the repository root inside the Dev Container:

| Command | Purpose |
| --- | --- |
| `make help` | Show the command help |
| `make install` | Install dependencies from `requirements.txt` |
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

The docker-* commands use the root compose.yaml; see [Docker Compose](#docker-compose).

Run these commands from the project root. Docker commands require Docker to be running (for example, through Docker Desktop on macOS). Press `Ctrl+C` to stop following logs; the services will keep running.

Ruff and mypy use the settings in `pyproject.toml`.
`make check` stops on the first failure and does not modify files.

Dependencies are installed during the container build, so `make install`
is usually only needed after changing `requirements.txt`.

## Contributing

Before starting a task, read the [GitHub Workflow Guides](docs/github-workflow/README.md) for commit style, task creation, branch naming, pull requests, reviews, and conflict resolution.

## Team

We are a team of Computer Science and Engineering students at Sogang University working on this project as part of the 2026-2 Capstone Design course.

**Track:** AI Healthcare  
**Project:** 흉부 X-ray 다중 질환 탐지 시스템 (CXR-CAD) 개발  
**English Title:** Chest X-ray Multi-Disease Detection System (CXR-CAD)

### Members
- Ha Anna Maria (Team Leader) - [ha-anna](https://github.com/ha-anna)
- Maksutova Aibike - [bimoonity](https://github.com/bimoonity)
- Zaripov Damir - [dkapro](https://github.com/dkapro)
- Mukhiddinova Malika - [likamuradovna](https://github.com/likamuradovna)
- Sadullaeva Madina - [madina1727](https://github.com/madina1727)


## Development setup

### 1. Get the code

```bash
git clone https://github.com/ha-anna/VisionX_CXR-CAD.git
cd VisionX_CXR-CAD
```

### 2. Open the Dev Container

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) (running) and [VS Code](https://code.visualstudio.com/) with the **Dev Containers** extension.

1. Open the folder in VS Code.
2. Press `F1` and choose **Dev Containers: Reopen in Container**.
3. Wait for the first build (several minutes; it installs PyTorch and the other packages from `requirements.txt`). Later starts are fast.

The Dev Container uses `Dockerfile.streamlit`, which has every package and needs no Hugging Face token. Your folder is mounted at `/workspace`, so changes are saved on your computer. Ports 8000 (API) and 8501 (dashboard) are forwarded.

Run `make check` to confirm the setup works. After you change `requirements.txt`, run `make install` or rebuild the container (`F1` → **Dev Containers: Rebuild Container**).

Without Docker, use Python 3.11: `python -m venv .venv`, activate it, then `make install`.

### 3. Add the model and data

The deployed model and the dataset are not in Git. (`models/best/` holds an older single DenseNet-121 that also works with `make api`, but its scores are not calibrated and it has no cutoffs.)

| What | Where | How to get it |
| --- | --- | --- |
| Trained ensemble (a folder with `inference_config.json` and `models/`) | `models/2026_11_23_ensemble/` | Ask the team leader. Then set `MODEL_BUNDLE_DIR=models/2026_11_23_ensemble` in `.env` (copy `.env.example`). |
| NIH ChestX-ray14 images and labels (only for training and evaluation) | `data/` | Download it yourself; see [docs/dataset/nih-chestxray14.md](docs/dataset/nih-chestxray14.md). |

Then start the API and the dashboard in two terminals with `make api` and `make dashboard`, and open http://localhost:8501.

### 4. Make a change

Create a branch from the task's issue, commit, and open a pull request. The steps and naming rules are in the [GitHub Workflow Guides](docs/github-workflow/README.md). Run `make check` before you push; CI runs the same lint and formatting checks on every pull request.

## Deployment

VisionX deploys the dashboard and inference API separately:

- **Streamlit dashboard on Render:** [Dashboard deployment guide](docs/dashboard/deployment.md).
- **FastAPI inference service on a VPS:** [API deployment guide](docs/api/deployment.md).
- **Model bundles hosted on Hugging Face:** [Model management guide](docs/api/model-management.md).

The dashboard connects to the API through its `API_URL` environment variable. See the [deployment overview](docs/deployment.md) for deployment order and verification.

Running the API locally requires a compatible model bundle. To develop the dashboard against an existing API, set `API_URL` before running `make dashboard`.

The root Docker Compose configuration still needs its model build arguments, build secret, and model mount aligned before it can serve as a working local quick-start. See the [API deployment guide](docs/api/deployment.md).
