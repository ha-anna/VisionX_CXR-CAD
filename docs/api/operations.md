# Operations and troubleshooting
[English](operations.md) | [한국어](operations.ko.md)
Use the variables and Compose helper from [configuration](configuration.md).

```bash
curl -i "${API_URL}/health"
compose ps
compose logs --tail=100 api caddy
docker stats --no-stream
df -h
docker system df
```

## Monitoring

The Compose health check targets internal API health, and the deployment workflow checks public HTTPS. External UptimeRobot monitoring is configured outside the repository and was reported by the operator during the earlier deployment. `/uptime` retrieves 30 UTC calendar days using a monitor-specific key and an eight-second upstream timeout. Successful results are cached for 60 seconds; requests never wait for UptimeRobot, so a slow or failing upstream cannot hold up `/health` or inference (see [endpoints](endpoints.md#uptime)). Missing or invalid history is null. Monitoring failure may return 503 independently of inference health.

## Troubleshooting

| Symptom | Action |
|---|---|
| Compose reports missing variables | Use the correct checkout and explicit environment file; never print secrets. Direct Docker inspection is an alternative. |
| Startup checkpoint permission error | Verify the runtime group can read files and traverse directories; fix Dockerfile and redeploy. |
| Public health fails but API is healthy | Inspect Caddy, DNS and TLS. |
| 429 | Wait for Retry-After. Quotas are per client IP (IPv6: per /64), or per dashboard viewer IP when `DASHBOARD_API_KEY` matches. If all dashboard users get 429 at once, check that the key is identical on the VPS and Render, and that `DASHBOARD_PROXY_HOPS` matches Render's proxy chain. |
| 503 | Inspect detail and logs; a busy slot (none free within the wait time) includes Retry-After, other failures may not. |
| API logs show only `172.x` client addresses | Every client shares one quota. Check that the API runs Uvicorn with `--forwarded-allow-ips` and that requests come through Caddy. |
| 413 | Check body/file size and image dimensions; proxy errors may have empty body. |
| HEAD /health returns 405 | Use GET; verify monitor configuration. |
| Deployment fails | Review workflow and container logs; follow recovery guidance in [deployment](deployment.md). |

```bash
compose logs --since 30m api | grep -E '503|429|413|415|400'
```

## Incident record — 2026-12-04

Switching to a non-root runtime caused checkpoint loading to fail with PermissionError. The Dockerfile was corrected to assign the model directory to the runtime group and grant group read/traversal permissions (`chgrp -R` and `chmod -R g+rX`). After redeployment the runtime identity, checkpoint readability and HTTPS model health were verified. Host root and container user are separate identities. Isolated tests did not catch this startup failure.

## Maintenance

Deploy through GitHub Actions, keep the host checkout clean, track artifact versions, inspect logs and resource usage after changes, protect credentials, and preserve known-good images and artifact settings. Avoid indiscriminate Docker pruning. A tested rollback procedure remains a follow-up.
