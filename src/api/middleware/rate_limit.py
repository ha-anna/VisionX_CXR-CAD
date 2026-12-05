import hmac
import ipaddress
import math
import os
import time
from collections import deque
from urllib.parse import parse_qs

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from src.api.config import RATE_LIMIT_WINDOW_SECONDS, RATE_LIMITS


def network_key(address: str) -> str:
    """One quota per IPv4 address or IPv6 /64, the block one subscriber is usually given.

    Counting single IPv6 addresses would let one client rotate through its /64 for a fresh
    quota on every request.
    """
    try:
        ip = ipaddress.ip_address(address.strip())
        if ip.version == 6:
            if ip.ipv4_mapped is not None:
                return str(ip.ipv4_mapped)
            return str(ipaddress.ip_network(f"{ip}/64", strict=False))
        return str(ip)
    except ValueError:
        return "unknown"


def client_id(scope: Scope) -> str:
    headers = dict(scope["headers"])  # ASGI header names are lowercase bytes
    key = os.getenv("DASHBOARD_API_KEY", "")

    if key and hmac.compare_digest(headers.get(b"x-visionx-key", b""), key.encode()):
        # All dashboard traffic arrives from the dashboard host, so the dashboard forwards its
        # viewer's IP. Trusted only with the shared key; a missing or invalid value shares one
        # "unknown" quota. Keyed by IP, not by session: a new session must not reset the quota.
        viewer = headers.get(b"x-visionx-client", b"").decode("latin-1")
        return "dashboard:" + network_key(viewer)

    client = scope.get("client")
    return "ip:" + (network_key(client[0]) if client else "unknown")


# Values FastAPI reads as False for a bool query parameter (case-insensitive).
FALSE_VALUES = {"0", "false", "f", "n", "no", "off"}


def charged_limits(path: str, query_string: bytes) -> list[str]:
    """The limits a request counts against.

    /predict also runs a Grad-CAM unless include_heatmap is turned off, so it uses the
    Grad-CAM allowance too; otherwise it would buy Grad-CAMs at the cheaper /predict rate.
    """
    if path != "/predict":
        return [path]
    values = parse_qs(query_string.decode("latin-1")).get("include_heatmap", ["true"])
    heatmap = values[-1].strip().lower() not in FALSE_VALUES  # FastAPI uses the last value
    return [path, "/gradcam"] if heatmap else [path]


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app
        self.requests: dict[tuple[str, str], deque[float]] = {}
        self.last_cleanup = 0.0

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope["path"]

        if scope["method"] != "POST" or path not in RATE_LIMITS:
            await self.app(scope, receive, send)
            return

        now = time.monotonic()
        window = RATE_LIMIT_WINDOW_SECONDS

        self.forget_idle_clients(now, window)
        client = client_id(scope)
        histories = []
        for limited_path in charged_limits(path, scope.get("query_string", b"")):
            history = self.requests.setdefault((client, limited_path), deque())
            # Remove expired requests.
            while history and now - history[0] >= window:
                history.popleft()
            histories.append((history, RATE_LIMITS[limited_path]))

        # Reject the request if any of its limits is used up; then it counts against none.
        full = [history for history, limit in histories if len(history) >= limit]
        if full:
            retry_after = max(max(1, math.ceil(window - (now - history[0]))) for history in full)
            response = JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please try again later."},
                headers={"Retry-After": str(retry_after)},
            )
            await response(scope, receive, send)
            return

        for history, _ in histories:
            history.append(now)
        await self.app(scope, receive, send)

    def forget_idle_clients(self, now: float, window: float) -> None:
        """Drop clients with no request in the last window, at most once per window."""
        if now - self.last_cleanup < window:
            return

        idle = [
            key
            for key, history in self.requests.items()
            if not history or now - history[-1] >= window
        ]
        for key in idle:
            del self.requests[key]

        self.last_cleanup = now
