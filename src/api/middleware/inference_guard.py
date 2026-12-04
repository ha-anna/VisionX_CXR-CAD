from anyio import CapacityLimiter, WouldBlock
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from src.api.config import (
    INFERENCE_RETRY_AFTER_SECONDS,
    MAX_CONCURRENT_INFERENCES,
)


class InferenceGuardMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app
        self.limiter = CapacityLimiter(MAX_CONCURRENT_INFERENCES)

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ):
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"] not in {"/predict", "/gradcam"}
        ):
            await self.app(scope, receive, send)
            return

        try:
            self.limiter.acquire_nowait()
        except WouldBlock:
            response = JSONResponse(
                status_code=503,
                content={"detail": ("The inference service is busy. Please try again shortly.")},
                headers={"Retry-After": str(INFERENCE_RETRY_AFTER_SECONDS)},
            )
            await response(scope, receive, send)
            return

        try:
            await self.app(scope, receive, send)
        finally:
            self.limiter.release()
