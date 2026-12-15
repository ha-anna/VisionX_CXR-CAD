# Configuration
[English](configuration.md) | [한국어](configuration.ko.md)
Use [.env.example](../../.env.example) for environment variable names. Never commit actual credentials.

## Production settings

| Variable | Purpose |
|---|---|
| `HF_REPO_ID` | Artifact repository |
| `HF_REVISION` | Immutable artifact revision recommended |
| `MODEL_ARCHIVE_NAME` | Archive filename |
| `MODEL_ARCHIVE_SHA256` | Expected archive digest |
| `MODEL_BUNDLE_DIR` | Container model path under `/workspace/models/` |
| `HF_TOKEN_FILE` | Host path to a Hugging Face token file. The model repository is public, so the token is optional for `docker build`; the production Compose file still mounts this file as the `hf_token` secret, so it must point to an existing file (it may be empty) |
| `API_DOMAIN` | Public hostname, no scheme or trailing slash |
| `UPTIMEROBOT_MONITOR_KEY` | Monitor-specific secret |
| `LOG_LEVEL` | API log level; `INFO` by default, `DEBUG` adds Grad-CAM steps |
| `DASHBOARD_API_KEY` | Optional secret shared with the dashboard; lets the API trust the viewer IP the dashboard forwards, so each viewer gets its own rate limit. Use the same value on both services |
| `FORWARDED_ALLOW_IPS` | Networks whose `X-Forwarded-For` Uvicorn trusts, that is where Caddy runs. Default `172.16.0.0/12,192.168.0.0/16` (Docker's private pools); never `*` |
| `IMAGE_TAG` | Application image tag; workflow uses commit SHA |
| `API_URL` | Dashboard backend base URL |

GitHub Actions secrets: `VPS_HOST`, `VPS_SSH_KEY`, `VPS_KNOWN_HOSTS`. The workflow loads production model, monitoring and dashboard-key settings from the host `.env`. Keep the token file and environment file restricted.

## Command conventions

Set these illustrative shell variables to match the environment before running examples; they are not new application requirements.

```bash
export API_URL=https://api.example.com
export DEPLOY_DIR=/path/to/checkout
export COMPOSE_PROJECT=your-project-name
export SAMPLE_IMAGE=/path/to/non-identifiable-sample.png
```

For production host inspection, set the project name and checkout to those used by the actual workflow, then define:

```bash
cd "$DEPLOY_DIR"
compose() {
  docker compose --project-name "$COMPOSE_PROJECT" --env-file .env -f deploy/compose.prod.yaml "$@"
}
compose config --quiet
```

For mutating operations use the intended `IMAGE_TAG` and verified configuration; routine inspection does not require changing it.

## Sources of truth

| Setting | Implementation |
|---|---|
| Upload formats, bytes, dimensions and pixels; rate and concurrency limits | [config.py](../../src/api/config.py) |
| Runtime user, dependencies, workers, trusted proxy headers | [Dockerfile](../../Dockerfile) and [requirements](../../requirements.txt) |
| Health checks, capabilities, ports and logging | [production Compose](../../deploy/compose.prod.yaml) |
| Proxy request body limit | [Caddyfile](../../Caddyfile) |
| Deployment path and project name | [workflow](../../.github/workflows/deploy-api.yaml) |

Application constants require rebuilding to change. Historical values are recorded in [testing](testing.md).
