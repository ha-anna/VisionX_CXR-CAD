# VisionX_CXR-CAD
Multi-label chest X-ray disease detection using NIH ChestX-ray14, DenseNet, EfficientNet, Grad-CAM, FastAPI, and Streamlit.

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
- Ha Anna Maria (Team Leader) - [ha-anna](https://github.com/ha-ana)
- Maksutova Aibike - [bimoonity](https://github.com/bimoonity)
- Zaripov Damir - [dkapro](https://github.com/dkapro)
- Mukhiddinova Malika - [likamuradovna](https://github.com/likamuradovna)
- Sadullaeva Madina - [madina1727](https://github.com/madina1727)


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

Running the API locally requires a compatible model bundle. To develop the dashboard against an existing API, set `API_URL` before running `make dashboard`.

The root Docker Compose configuration still needs its model build arguments, build secret, and model mount aligned before it can serve as a working local quick-start. See the [API deployment guide](docs/api/deployment.md).
