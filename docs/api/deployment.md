# Production deployment

![Deployment pipeline](assets/deployment.svg)

## Prerequisites

A Linux VPS with Git, Docker Engine, Compose and BuildKit; repository access; DNS pointing the configured API hostname to the host; HTTP/HTTPS reachability; SSH deployment credentials and verified host key; production `.env` and model token file. Use [configuration](configuration.md) for variable names. The workflow connects as the `deploy` user, which owns the checkout and belongs to the `docker` group; the checkout path and project name are fixed in the workflow. Changing hosts requires updating those settings.

## Automated deployment

[deploy-api.yaml](../../.github/workflows/deploy-api.yaml) is authoritative. The workflow runs CI, validates the branch and commit, connects using strict SSH host verification, acquires a server-side lock, rejects dirty checkouts, fetches main and checks out the exact commit. It validates Compose without printing secrets, builds the API while the old service runs, checks that the new image's model gives the recorded scores for the sample X-ray (`python -m src.models.score_check`, see [model management](model-management.md)) and stops before replacing anything if it does not, pulls Caddy, replaces services and waits for health. It validates/reloads Caddy and checks public HTTPS health. Temporary SSH credentials are cleaned up.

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

Automatic rollback is not implemented. Inspect workflow logs and running containers before intervening. Record the last known-good commit, image and model settings. Restore compatible source and artifact settings using an approved recovery deployment; a revert on main can trigger the normal workflow. Do not blindly run `compose up` with an unspecified image tag. A tested rollback procedure remains a follow-up.

## Local development caveat

The root `compose.yaml` is for local development only: it runs the API and dashboard from the `dev` image with the repository mounted and expects the model bundle in `models/` (`make download-models`). Start it with `make docker-up`; the API is on `localhost:8000` and the dashboard on `localhost:8501`. Production uses `deploy/compose.prod.yaml`.

See the [deployment overview](../deployment.md) for the API and dashboard hosting arrangement. The earlier FastAPI-on-Render guide is preserved under [legacy documentation](../legacy/render-api-deployment.md). The GitHub Actions workflow and Caddyfile implement the production deployment.
