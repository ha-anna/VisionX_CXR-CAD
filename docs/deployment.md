# VisionX deployment overview
[English](deployment.md) | [한국어](deployment.ko.md)
The current deployment has two independently deployed services: the Streamlit dashboard on Render and the FastAPI inference service on a VPS. The dashboard sends server-side requests to the API over HTTPS. Hugging Face stores the model bundle used when building the API image.

| Component | Deployment guide | Configuration entry point |
| --- | --- | --- |
| Streamlit dashboard on Render | [Dashboard deployment](dashboard/deployment.md) | `Dockerfile.streamlit` and Render service settings |
| FastAPI on the production VPS | [API deployment](api/deployment.md) | Production Compose and the API deployment workflow |
| Model artifacts | [Model management](api/model-management.md) | Pinned Hugging Face revision and archive checksum |

## Deploy and verify

1. Deploy the API using its deployment guide. Verify `/health` and a sample prediction.
2. Set the Render dashboard's `API_URL` to the API's externally reachable HTTPS base URL.
3. Deploy the dashboard and verify `/_stcore/health`.
4. Complete the dashboard [manual verification checklist](dashboard/testing-and-operations.md), including a prediction and finding-specific Grad-CAM.

A healthy dashboard process does not prove that the API or model inference is available. Check each service and the complete user flow separately.

## Earlier Render API setup

The previous contents of this file are preserved in [Render API deployment](legacy/render-api-deployment.md). That guide describes hosting FastAPI on Render, not deploying the current Streamlit service. Its old memory observations are historical and should not be used to size the dashboard.
