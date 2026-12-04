# Architecture

![Runtime architecture](assets/architecture.svg)

The browser interacts with Streamlit, which sends server-side HTTP requests to FastAPI. Caddy terminates TLS and forwards requests over the Docker network; the API port is not published in production. The production host is currently a VPS. The dashboard is deployed separately.

## Startup

The FastAPI lifespan resolves `MODEL_BUNDLE_DIR`, loads an ensemble if `inference_config.json` exists, otherwise requires `model.pth` and `config.json`. Ensemble thresholds, when present, must cover all labels and be numeric within [0,1]. Startup fails if required artifacts cannot load. Models are reused in memory. Production uses CPU and one Uvicorn worker.

## Request lifecycle

![Request protection](assets/request-protection.svg)

Rate limiting precedes the shared inference guard. The guard holds capacity across parsing, validation, inference and response, releasing it in a finally block. Expensive model operations run in a thread pool; model locks protect shared operations. Health requests bypass the inference middleware. Caddy enforces its body limit during reads, not necessarily before middleware executes.

## Inference

![Inference pipeline](assets/inference.svg)

See [model management](model-management.md) for aggregation and calibration. Single-host deployment, process-local limits and no inference queue are deliberate current constraints.

Sources: [API entry point](../../src/api/main.py), [middleware](../../src/api/middleware/), [production Compose](../../deploy/compose.prod.yaml), [inference](../../src/models/inference.py).
