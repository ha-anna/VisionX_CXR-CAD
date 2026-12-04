# Production deployment

![Deployment pipeline](assets/deployment.svg)

## Prerequisites

A Linux VPS with Git, Docker Engine, Compose and BuildKit; repository access; DNS pointing the configured API hostname to the host; HTTP/HTTPS reachability; SSH deployment credentials and verified host key; production `.env` and model token file. Use [configuration](configuration.md) for variable names. The current workflow uses root SSH and a fixed checkout path/project name defined in the workflow. Changing hosts requires updating those settings.

## Automated deployment

[deploy-api.yaml](../../.github/workflows/deploy-api.yaml) is authoritative. The workflow runs CI, validates the branch and commit, connects using strict SSH host verification, acquires a server-side lock, rejects dirty checkouts, fetches main and checks out the exact commit. It validates Compose without printing secrets, builds the API while the old service runs, pulls Caddy, replaces services and waits for health. It validates/reloads Caddy and checks public HTTPS health. Temporary SSH credentials are cleaned up.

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

The supplied root `compose.yaml` builds the production Dockerfile without required artifact arguments and BuildKit secret. Its local model mount also differs from the default bundle path. It is not a verified quick-start. Align those settings or use a separately verified local workflow before documenting local startup.

See the [deployment overview](../deployment.md) for the API and dashboard hosting arrangement. The earlier FastAPI-on-Render guide is preserved under [legacy documentation](../legacy/render-api-deployment.md). `deploy/deploy.sh` and `deploy/nginx.conf` are empty placeholders in the reviewed checkout; the GitHub Actions workflow and Caddyfile implement the production deployment.
