[English](local-development.md) | [한국어](local-development.ko.md)

# Dashboard local development

Run commands from the repository root. Use Python 3.11, matching [Dockerfile.streamlit](../../Dockerfile.streamlit), and an API that is already running.

## Install and start

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export API_URL="https://api.example.com"
make dashboard
```

Use your actual API base URL. Open `http://localhost:8501`. The Make target runs:

```bash
python -m streamlit run src/dashboard/app.py --server.address=0.0.0.0 --server.port=8501
```

The project requirements include backend and ML dependencies as well as Streamlit. This is the repository's shared environment, not a minimal frontend-only dependency set.

For a local API, configure its model bundle using the [API guides](../api/README.md), run `make api` in another terminal, and start the dashboard with `API_URL=http://localhost:8000`. Dashboard setup alone does not provision model artifacts.

## Run the API and dashboard with Docker

To run both locally without a remote API, download the model bundle once and start Compose from the repository root (Docker Desktop must be running):

```bash
make download-models
make docker-up
```

Open `http://localhost:8501`. The dashboard calls the local API at `http://api:8000`. Stop both with `make docker-down`. The Dev Container forwards the same ports (8000 and 8501); close it or stop forwarding those ports before running `make docker-up`.

## Match the Docker startup cover

The local Make target does not run the startup-cover patch. To reproduce that layer in a compatible installed environment:

```bash
python scripts/patch_streamlit_loading.py
```

Run the dashboard again after patching. To restore the original installed template:

```bash
python scripts/patch_streamlit_loading.py --restore
```

The patch is tied to the Streamlit version described in [configuration](configuration.md).

## Validate changes

Run `make lint`, `make format-check` and `make test` for repository checks. Complete the [manual dashboard checklist](testing-and-operations.md) for viewer changes; backend unit tests do not verify the custom component's browser behavior.
