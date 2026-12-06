[English](README.md) | [한국어](README.ko.md)

# VisionX Streamlit dashboard

The dashboard lets users upload a chest X-ray, request analysis from FastAPI, inspect finding-specific Grad-CAM, and print a review report. It runs on Render as a separate Streamlit service; the API owns model loading and inference.

VisionX is an educational and research prototype, not a clinical diagnostic system. Use the bundled sample or de-identified test images for demonstrations.

## Guides

| Guide | Contents |
| --- | --- |
| [Design decisions](design.md) | Redesign goals, screens, how scores, cutoffs and flags are shown, implemented vs planned |
| [Architecture](architecture.md) | Custom component, event handling, state and API integration |
| [Configuration](configuration.md) | API URL, upload limits, assets and startup cover |
| [Local development](local-development.md) | Run the dashboard against an existing API |
| [Render deployment](deployment.md) | Docker settings, start command and health checks |
| [User workflow](user-workflow.md) | Upload, analyze, inspect, replace and print |
| [Testing and operations](testing-and-operations.md) | Manual checks, troubleshooting and upgrade considerations |

## Quick start

From the repository root, with the project dependencies installed:

```bash
export API_URL="https://api.example.com"
make dashboard
```

Replace the example URL with your API base URL, then open `http://localhost:8501`. `API_URL` is read by the Streamlit process; it is not the dashboard's public URL. See [local development](local-development.md) for setup.

## Source entry points

- [Application entry point](../../src/dashboard/app.py)
- [Source directory guide](../../src/dashboard/README.md)
- [Dockerfile](../../Dockerfile.streamlit)
- [API documentation](../api/README.md)
- [Deployment overview](../deployment.md)
