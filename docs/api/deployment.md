# Production deployment
[English](deployment.md) | [한국어](deployment.ko.md)
![Deployment pipeline](assets/deployment.svg)

## Prerequisites

A Linux VPS with Git, Docker Engine, Compose and BuildKit; repository access; DNS pointing the configured API hostname to the host; HTTP/HTTPS reachability; SSH deployment credentials and verified host key; production `.env` and model token file. Use [configuration](configuration.md) for variable names. The workflow connects as the `deploy` user, which owns the checkout and belongs to the `docker` group; the checkout path and project name are fixed in the workflow. Changing hosts requires updating those settings.

## Automated deployment

[deploy-api.yaml](../../.github/workflows/deploy-api.yaml) is authoritative. The workflow runs CI, validates the branch and commit, connects using strict SSH host verification, acquires a server-side lock, rejects dirty checkouts, fetches main and checks out the exact commit. It validates Compose without printing secrets, builds the API while the old service runs, checks that the new image's model gives the recorded scores for the sample X-ray (`python -m src.models.score_check`, see [model management](model-management.md)) and stops before replacing anything if it does not, pulls Caddy, replaces services and waits for health; if the new services do not become healthy, it starts the previous API image again and the run still fails. It validates/reloads Caddy and checks public HTTPS health. Temporary SSH credentials are cleaned up.

The build downloads and verifies the model archive; the API starts with the embedded artifacts. Caddy publishes HTTP/HTTPS and forwards internally. Named volumes preserve Caddy state.

## Verification

Use the `compose` helper in [configuration](configuration.md).

```bash
compose ps
compose logs --tail=100 api caddy
curl --fail "${API_URL}/health"
```

Follow [testing](testing.md) for functional smoke checks. Do not assume a successful build implies successful startup.

## Failure and recovery

Before replacing the API, the workflow records the tag of the running API image. If `compose up --wait` fails, it starts that image again and reports whether the rollback became healthy; the workflow run fails either way, so the failed commit stays visible. There is nothing to roll back to on a first deployment, and a failure of the rollback itself needs manual recovery: inspect workflow logs and running containers, then start a known-good image with `IMAGE_TAG=<commit> compose up --detach --no-build --wait api`, or revert on main to trigger the normal workflow. Images of earlier deployments stay on the host until pruned. The workflow stops earlier, before anything is replaced, if the score check fails.

## Local development caveat

The root `compose.yaml` is for local development only: it runs the API and dashboard from the `dev` image with the repository mounted and expects the model bundle in `models/` (`make download-models`). Start it with `make docker-up`; the API is on `localhost:8000` and the dashboard on `localhost:8501`. Production uses `deploy/compose.prod.yaml`.

See the [deployment overview](../deployment.md) for the API and dashboard hosting arrangement. The earlier FastAPI-on-Render guide is preserved under [legacy documentation](../legacy/render-api-deployment.md). The GitHub Actions workflow and Caddyfile implement the production deployment.
