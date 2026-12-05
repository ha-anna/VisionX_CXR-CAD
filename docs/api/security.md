# Security

![Request protection](assets/request-protection.svg)

## Network and container controls

Caddy is the public HTTPS entry point; the API port is exposed only on the Docker network. The earlier operator-reported VPS configuration used a deny-incoming firewall with SSH and web traffic permitted. Current host firewall state must be checked on the VPS; it is not defined by this repository. Docker port publishing must be considered separately. Production runs the API as a non-root user, drops all Linux capabilities and prevents privilege escalation. Log rotation limits log growth. See [Dockerfile](../../Dockerfile), [Compose](../../deploy/compose.prod.yaml) and [Caddyfile](../../Caddyfile).

## Admission control

The sliding-window limiter tracks timestamps in memory per client and protected POST path. A client is the caller's IP address, which Uvicorn reads from the `X-Forwarded-For` header set by Caddy. Dashboard requests that carry a valid `DASHBOARD_API_KEY` are counted per browser session instead, because all dashboard traffic arrives from the dashboard host's IP. Clients idle for a full window are forgotten. The limiter returns 429 with `Retry-After` when exhausted. Invalid and busy requests consume allowance because rate limiting runs first. Limits are process-local and reset on restart. After the upload is read and validated, the endpoint takes the shared AnyIO capacity limiter. A request waits up to `INFERENCE_QUEUE_TIMEOUT_SECONDS` for the slot, then receives 503 with `Retry-After`. Slow uploads do not hold the slot, and invalid uploads are rejected without waiting for it. See the [rate limiter](../../src/api/middleware/rate_limit.py), [inference slot](../../src/api/inference_slot.py) and [configuration](configuration.md).

## Uploads and artifacts

Validate byte size, decoded format, dimensions, total pixels and decodability. DICOM uploads are de-identified before any processing: patient and visit identifiers and private tags are removed, and only the converted PNG continues, so no DICOM metadata reaches the model, logs, Grad-CAM or the PDF report. Text burned into the image pixels cannot be removed; such files are rejected only when they declare `BurnedInAnnotation = YES`. Pillow decompression bomb errors are handled. Compressed DICOM transfer syntaxes (deflate, RLE, JPEG and others) are refused from the file meta header before pydicom parses the dataset, and DICOM images share the PNG/JPEG dimension and pixel limits. Caddy independently limits request body size. These checks do not establish that an image is a chest X-ray. Model downloads use a BuildKit secret and SHA-256 integrity check; trust the source of the expected digest.

## Remaining risks

Public inference has no application authentication in the supplied implementation. `DASHBOARD_API_KEY` only identifies dashboard sessions for rate limiting; it does not restrict access. Reloading the dashboard starts a new session with a fresh allowance, and direct callers can rotate IP addresses; the single inference slot still bounds total load. Uvicorn trusts forwarded client addresses from any peer (`--forwarded-allow-ips "*"`), which is safe only while the API port stays unpublished behind Caddy. Deployment uses a dedicated `deploy` user; membership of the `docker` group is effectively root-equivalent on the host. Root can log in only with SSH keys (`PermitRootLogin prohibit-password`); password login for root is disabled. No explicit CPU/memory limits, read-only filesystem, distributed limiter, high availability or automatic rollback are configured in the supplied production setup. External firewall and IPv6 reachability were not independently verified. Do not submit identifiable patient images. This is not a security audit or clinical certification.
