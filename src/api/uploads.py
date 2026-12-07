import io

import anyio
from anyio import CapacityLimiter
from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from src.api.config import (
    ALLOWED_FORMATS,
    MAX_IMAGE_HEIGHT,
    MAX_IMAGE_PIXELS,
    MAX_IMAGE_WIDTH,
    MAX_UPLOAD_BYTES,
)
from src.api.dicom import DicomError, dicom_to_png, looks_like_dicom


async def read_upload(file: UploadFile, limiter: CapacityLimiter | None = None):
    """Return (image_bytes, PIL image) for a PNG, JPEG or DICOM upload.

    DICOM files are de-identified and converted to PNG here, so everything after this
    point receives PNG bytes and never sees patient identifiers.

    Decoding is CPU-bound, so it runs in a worker thread and the event loop keeps serving
    other requests (including /health). ``limiter`` caps how many uploads decode at once.
    """
    data = await file.read(MAX_UPLOAD_BYTES + 1)

    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail="File too large.",
        )

    return await anyio.to_thread.run_sync(decode_upload, data, file.filename, limiter=limiter)


def decode_upload(data: bytes, filename: str | None):
    """Validate and decode upload bytes. Blocking: call it from a worker thread."""
    if looks_like_dicom(data, filename):
        try:
            return dicom_to_png(data)
        except DicomError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        image = Image.open(io.BytesIO(data))

        if image.format not in ALLOWED_FORMATS:
            raise HTTPException(
                status_code=415,
                detail="Only PNG, JPEG and DICOM are supported.",
            )

        width, height = image.size

        if (
            width > MAX_IMAGE_WIDTH
            or height > MAX_IMAGE_HEIGHT
            or width * height > MAX_IMAGE_PIXELS
        ):
            raise HTTPException(
                status_code=413,
                detail="Image dimensions exceed the allowed limit.",
            )

        image.load()

    except Image.DecompressionBombError as exc:
        raise HTTPException(
            status_code=413,
            detail="Image dimensions exceed the allowed limit.",
        ) from exc

    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=400,
            detail="File is not a valid image.",
        ) from exc

    return data, image
