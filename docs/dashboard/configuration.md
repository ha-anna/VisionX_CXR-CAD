[English](configuration.md) | [한국어](configuration.ko.md)

# Dashboard configuration

## Runtime settings

| Setting | Purpose | Source |
| --- | --- | --- |
| `API_URL` | FastAPI base URL, reachable from the Streamlit server | [settings.py](../../src/dashboard/settings.py) |
| `DASHBOARD_API_KEY` | Optional secret matching the API's value; lets the API rate-limit each viewer IP separately | [settings.py](../../src/dashboard/settings.py) |
| `DASHBOARD_PROXY_HOPS` | Number of proxies in front of the dashboard that append to `X-Forwarded-For` (default `2`, for Render: Cloudflare appends the viewer's IP, then Render's proxy appends Cloudflare's edge IP); the viewer IP is read that many entries from the right | [settings.py](../../src/dashboard/settings.py) |
| `PORT` | Listening port supplied by Render and consumed by the start command | [Deployment guide](deployment.md) |
| `MAX_BYTES` | Dashboard upload byte limit | [settings.py](../../src/dashboard/settings.py) |
| `LABELS` | Expected disease labels in the prediction response | [settings.py](../../src/dashboard/settings.py) |
| `SAMPLE_IMAGE` and `FAVICON` | Bundled asset paths | [settings.py](../../src/dashboard/settings.py) |
| `MAX_DICOM_BYTES` | DICOM upload limit | [settings.py](../../src/dashboard/settings.py) |

When `API_URL` is unset, the code defaults to `http://localhost:8000` and removes trailing slashes. An explicitly empty value does not use that default. Set a nonempty HTTPS base URL in Render; `localhost` would refer to the dashboard container.

The dashboard reads the process environment directly. Merely editing a local `.env` file does not load it into the dashboard. Export the value before starting Streamlit, or set it in Render's environment settings. Restart or redeploy after changing it.

The dashboard accepts PNG and JPEG up to `MAX_BYTES` (10 MiB) and DICOM up to `MAX_DICOM_BYTES` (17 MiB), and images within the API's dimension limits (8192 px per side, 16 MP; see [images.py](../../src/dashboard/services/images.py)). The DICOM limit stays below Streamlit's 25 MB browser-message limit after base64 encoding; DICOM images are converted and, if needed, shrunk to fit `MAX_BYTES` before they are sent to the API. The API and reverse proxy enforce their own limits; consult [API configuration](../api/configuration.md) instead of assuming the frontend limit is the only restriction.

## API requests

All API calls share one `requests.Session`, so later calls reuse an open HTTPS connection. Grad-CAM requests send the `image_id` returned by `/predict` and upload the file only if the API no longer knows it. Both prediction and Grad-CAM use a 30-second connection and upload timeout and a 60-second read timeout (`REQUEST_TIMEOUT`). In `requests`, the first value also limits sending the upload, so it must cover sending an X-ray of up to 10 MB from Render to the VPS; at 5 seconds, slower uploads were reset and shown as "Could not reach the analysis service". These values are implemented in [api_client.py](../../src/dashboard/services/api_client.py), not environment variables. A read timeout is not a guaranteed total execution deadline. When `DASHBOARD_API_KEY` is set, both requests also send `X-VisionX-Key` and `X-VisionX-Client`, the viewer's IP (see [api_client.py](../../src/dashboard/services/api_client.py)). Entries further left in `X-Forwarded-For` were written by the browser and are ignored. Without the key, all dashboard users share the dashboard host's rate limit.

The dashboard does not need a model bundle, Hugging Face download token, API-domain setting or UptimeRobot key to make these requests. Those belong to the API deployment. Its Dockerfile installs only [`requirements/dashboard.txt`](../../requirements/dashboard.txt): no PyTorch, OpenCV or test tools.

## Appearance and assets

[.streamlit/config.toml](../../.streamlit/config.toml) configures the outer Streamlit theme. The custom viewer has its own [stylesheet](../../src/dashboard/components/viewer/viewer.css), theme toggle and [English/Korean copy](../../src/dashboard/components/viewer/i18n/copy.js).

Keep the component's fonts, image assets and relative paths together. The sample is under `src/dashboard/components/viewer/assets/`; page icons are under `src/dashboard/assets/`.

## Startup cover

The [patch script](../../scripts/patch_streamlit_loading.py) currently requires Streamlit `1.66.1`. Review it together with [requirements.txt](../../requirements.txt) when upgrading Streamlit. The patch changes an internal package template and checks the version before writing it. Its original template backup supports `--restore` in an installed environment; the next Docker build applies the patch again.
