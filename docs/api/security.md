# Security

![Request protection](assets/request-protection.svg)

## Network and container controls

Caddy is the public HTTPS entry point; the API port is exposed only on the Docker network. The earlier operator-reported VPS configuration used a deny-incoming firewall with SSH and web traffic permitted. Current host firewall state must be checked on the VPS; it is not defined by this repository. Docker port publishing must be considered separately. Production runs the API as a non-root user, drops all Linux capabilities and prevents privilege escalation. Log rotation limits log growth. See [Dockerfile](../../Dockerfile), [Compose](../../deploy/compose.prod.yaml) and [Caddyfile](../../Caddyfile).

## Admission control

The sliding-window limiter tracks timestamps per protected POST path in memory. It returns 429 with `Retry-After` when exhausted. Invalid and busy requests consume allowance because rate limiting runs first. Limits are global and reset on restart. The shared AnyIO capacity limiter rejects overlapping requests with 503 and `Retry-After`; it does not queue. Slow uploads may hold the slot. See [middleware](../../src/api/middleware/) and [configuration](configuration.md).

## Uploads and artifacts

Validate byte size, decoded format, dimensions, total pixels and decodability. Pillow decompression bomb errors are handled. Caddy independently limits request body size. These checks do not establish that an image is a chest X-ray. Model downloads use a BuildKit secret and SHA-256 integrity check; trust the source of the expected digest.

## Remaining risks

Public inference has no application authentication in the supplied implementation. Global quotas allow one client to exhaust shared capacity. SSH hardening was deferred; root/password login was observed enabled before deployment. Verify key access before changing it. No explicit CPU/memory limits, read-only filesystem, distributed limiter, high availability or automatic rollback are configured in the supplied production setup. External firewall and IPv6 reachability were not independently verified. Do not submit identifiable patient images. This is not a security audit or clinical certification.
