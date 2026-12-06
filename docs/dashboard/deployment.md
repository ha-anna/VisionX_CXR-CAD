[English](deployment.md) | [한국어](deployment.ko.md)

# Deploy the Streamlit dashboard on Render

Deploy the dashboard as its own Render web service. It uses the repository's `Dockerfile.streamlit` and connects to the separately deployed API through `API_URL`. The older Render API guide is [archived separately](../legacy/render-api-deployment.md).

## Service settings

| Render setting | Value |
| --- | --- |
| Service type | Web Service |
| Language or runtime | Docker |
| Repository and branch | The repository and branch intended for the dashboard release |
| Root directory | Repository root |
| Dockerfile path | `./Dockerfile.streamlit` |
| Docker build context | Repository root (`.`) |
| Environment variable `API_URL` | Public HTTPS base URL of the FastAPI service |
| Environment variable `DASHBOARD_API_KEY` | Same secret as in the API's `.env`; optional, enables per-viewer rate limits |
| Environment variable `DASHBOARD_PROXY_HOPS` | Optional; default `2`, right for Render (Cloudflare, then Render's proxy). Proxies in front of the dashboard that append to `X-Forwarded-For` |
| Health check path | `/_stcore/health` |
| Docker Command | Command below |

Set **Docker Command** to:

```bash
/bin/sh -c 'exec python -m streamlit run src/dashboard/app.py --server.address=0.0.0.0 --server.port="$PORT" --server.headless=true'
```

The shell expands Render's `PORT` value. Binding to `0.0.0.0` allows Render to route traffic to the service. See [Render web services](https://render.com/docs/web-services).

The current [Dockerfile](../../Dockerfile.streamlit) ends with `CMD ["python", "--version"]`. Without the command override, the container prints the Python version and exits. Render supports overriding `CMD` in the Docker Command field. See [Docker on Render](https://render.com/docs/docker).

Streamlit's health endpoint is `/_stcore/health`; the inference API uses `/health`. See [Streamlit's Docker guide](https://docs.streamlit.io/deploy/tutorials/docker).

## Build and configuration boundaries

The Dockerfile installs the shared dependencies, copies the application and applies the Streamlit startup cover. It does not download model weights. Set API model credentials and bundle configuration on the API deployment, not on this dashboard service.

Keep private files out of the build context. The repository has a Dockerfile-specific [ignore file](../../Dockerfile.streamlit.dockerignore). Review that file before local builds: its current exclusions do not include all of the secret and virtual-environment patterns in the root `.dockerignore`. Dockerfile-specific ignore rules take precedence over the root file. See [Docker build context rules](https://docs.docker.com/build/building/context/#filename-and-location).

## Verify a release

After the service deploys, set these illustrative shell variables to your actual service URLs:

```bash
export DASHBOARD_URL="https://dashboard.example.com"
export API_URL="https://api.example.com"
curl --fail --show-error "${DASHBOARD_URL}/_stcore/health"
curl --fail --show-error "${API_URL}/health"
```

Then open the dashboard, load the sample, run analysis and select a finding to check Grad-CAM. Verify both languages, image replacement and report printing using the [checklist](testing-and-operations.md).

A successful Streamlit health check only confirms the dashboard process responds. It does not test the viewer assets, API connection or model inference.

## Rollback

Redeploy a known-good dashboard commit and restore its compatible `API_URL` configuration if that changed. Repeat the health and user-flow checks. Rolling back the dashboard does not roll back the API or its model bundle.
