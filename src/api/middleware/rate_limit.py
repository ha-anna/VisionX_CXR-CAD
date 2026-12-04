import math
import time
from collections import deque

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from src.api.config import (
    RATE_LIMIT_WINDOW_SECONDS,
    RATE_LIMITS,
)


class RateLimitMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app
        self.requests: dict[str, deque[float]] = {path: deque() for path in RATE_LIMITS}

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope["path"]

        if scope["method"] != "POST" or path not in RATE_LIMITS:
            await self.app(scope, receive, send)
            return

        now = time.monotonic()
        history = self.requests[path]
        window = RATE_LIMIT_WINDOW_SECONDS
        limit = RATE_LIMITS[path]

        # Remove expired requests.
        while history and now - history[0] >= window:
            history.popleft()

        # Reject requests exceeding the limit.
        if len(history) >= limit:
            retry_after = max(
                1,
                math.ceil(window - (now - history[0])),
            )

            response = JSONResponse(
                status_code=429,
                content={"detail": ("Too many requests. Please try again later.")},
                headers={"Retry-After": str(retry_after)},
            )

            await response(scope, receive, send)
            return

        history.append(now)

        await self.app(scope, receive, send)
