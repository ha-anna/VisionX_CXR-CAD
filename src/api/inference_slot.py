from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import anyio
from anyio import CapacityLimiter
from fastapi import HTTPException, Request

from src.api.config import INFERENCE_QUEUE_TIMEOUT_SECONDS, INFERENCE_RETRY_AFTER_SECONDS


@asynccontextmanager
async def inference_slot(request: Request) -> AsyncIterator[None]:
    """Hold the shared inference slot; wait briefly, then answer 503 if it stays busy."""
    limiter: CapacityLimiter = request.app.state.inference_limiter

    try:
        limiter.acquire_nowait()
    except anyio.WouldBlock:
        try:
            with anyio.fail_after(INFERENCE_QUEUE_TIMEOUT_SECONDS):
                await limiter.acquire()
        except TimeoutError:
            raise HTTPException(
                status_code=503,
                detail="The inference service is busy. Please try again shortly.",
                headers={"Retry-After": str(INFERENCE_RETRY_AFTER_SECONDS)},
            ) from None

    try:
        yield
    finally:
        limiter.release()
