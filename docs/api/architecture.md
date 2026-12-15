# Architecture
[English](architecture.md) | [한국어](architecture.ko.md)
![Runtime architecture](assets/architecture.svg)

The browser interacts with Streamlit, which sends server-side HTTP requests to FastAPI. Caddy terminates TLS and forwards requests over the Docker network; the API port is not published in production. The API runs as exactly one Uvicorn worker: rate limits, the uptime cache and the single inference slot are kept in that process, so more workers would multiply every limit and the model's memory ([test_deploy_config.py](../../tests/test_deploy_config.py) checks the setting). The production host is currently a VPS. The dashboard is deployed separately.

## Startup

The FastAPI lifespan resolves `MODEL_BUNDLE_DIR` and loads the ensemble described by `inference_config.json`; startup fails if that file is missing or its labels differ from `src/data/labels.py`. Ensemble thresholds, when present, must cover all labels and be numeric within [0,1]. Startup fails if required artifacts cannot load. Models are reused in memory. Production uses CPU and one Uvicorn worker.

## Request lifecycle

![Request protection](assets/request-protection.svg)

Rate limiting runs first, as middleware, per client and endpoint. FastAPI then receives and parses the multipart upload, and the endpoint validates and decodes it in a worker thread, at most `MAX_CONCURRENT_DECODES` at a time, so the event loop keeps answering other requests. Only valid requests take the shared inference slot, waiting up to `INFERENCE_QUEUE_TIMEOUT_SECONDS` before a 503; the slot covers model work and is released in a finally block. Expensive model operations run in a thread pool; model locks protect shared operations. Health requests bypass rate limiting and the slot. Caddy enforces its body limit during reads, not necessarily before middleware executes.

## Inference

![Inference pipeline](assets/inference.svg)

See [model management](model-management.md) for aggregation and calibration. Single-host deployment, process-local limits and a short in-process wait instead of a durable inference queue are deliberate current constraints.

Sources: [API entry point](../../src/api/main.py), [middleware](../../src/api/middleware/), [inference slot](../../src/api/inference_slot.py), [production Compose](../../deploy/compose.prod.yaml), [inference](../../src/models/inference.py).
