import base64
import io

import numpy as np
from PIL import Image
from settings import MAX_BYTES, MAX_DICOM_BYTES

from src.api.config import MAX_IMAGE_HEIGHT, MAX_IMAGE_PIXELS, MAX_IMAGE_WIDTH
from src.api.dicom import dicom_to_png, looks_like_dicom

# Neutral name: hospital file names often contain the patient's name or number.
DICOM_NAME = "DICOM X-ray"

# The browser gets at most this preview; the original stays on the server for the API and the
# PDF report. The view, preview included, is sent to the browser again on every rerun.
PREVIEW_MAX_SIDE = 2048
PREVIEW_MAX_BYTES = 2 * 1024 * 1024


class ImageTooLarge(ValueError):
    """The image has more pixels than the API accepts."""


def is_dicom(raw, name=""):
    return looks_like_dicom(raw, name)


def size_limit(name):
    return MAX_DICOM_BYTES if name.lower().endswith((".dcm", ".dicom")) else MAX_BYTES


def dicom_as_png(raw):
    """De-identified PNG used for the preview, the model, Grad-CAM and the report."""
    png, image = dicom_to_png(raw)
    side = 3000
    while len(png) > MAX_BYTES:
        image.thumbnail((side, side), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        png, side = buffer.getvalue(), side * 3 // 4
    return png


def decode_image(raw):
    with Image.open(io.BytesIO(raw)) as image:
        if image.format not in {"PNG", "JPEG"}:
            raise ValueError("Only PNG and JPEG images are supported.")

        # Same limits as the API (src/api/config.py), checked before the pixels are decoded:
        # a small, highly compressed file can otherwise expand to hundreds of megabytes.
        width, height = image.size
        if (
            width > MAX_IMAGE_WIDTH
            or height > MAX_IMAGE_HEIGHT
            or width * height > MAX_IMAGE_PIXELS
        ):
            raise ImageTooLarge("Image dimensions exceed the allowed limit.")

        image.load()

        return image.convert("RGB")


# Chest X-rays are grayscale. A pixel counts as colored when its red, green and blue values
# differ by more than this, which JPEG noise and a slight tint in a grayscale X-ray stay below.
COLOR_SPREAD = 30
# Share of colored pixels above which an upload is treated as a color picture.
COLOR_SHARE = 0.05


def looks_colored(image):
    """True when an RGB image is clearly in color, so probably not a chest X-ray.

    This is only a hint for the user: it misses grayscale pictures that are not X-rays.
    """
    small = image.copy()
    small.thumbnail((256, 256))
    pixels = np.asarray(small, dtype=np.int16)
    spread = pixels.max(axis=2) - pixels.min(axis=2)
    return bool((spread > COLOR_SPREAD).mean() > COLOR_SHARE)


def preview_url(raw, image, mime):
    """Data URL for the browser: the upload itself if small, otherwise a smaller JPEG."""
    if max(image.size) <= PREVIEW_MAX_SIDE and len(raw) <= PREVIEW_MAX_BYTES:
        return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"

    preview = image.copy()
    preview.thumbnail((PREVIEW_MAX_SIDE, PREVIEW_MAX_SIDE), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    preview.save(buffer, format="JPEG", quality=90)
    return f"data:image/jpeg;base64,{base64.b64encode(buffer.getvalue()).decode('ascii')}"


def heatmap_on_image(xray, heatmap, layer):
    """Put a Grad-CAM response on top of the original image, as the viewer does by default."""
    if layer is None:
        return decode_image(base64.b64decode(heatmap, validate=True)).resize(xray.size)
    with Image.open(io.BytesIO(base64.b64decode(layer, validate=True))) as source:
        colors = source.convert("RGBA").resize(xray.size, Image.Resampling.BILINEAR)
    colors.putalpha(colors.getchannel("A").point(lambda value: round(value * 0.45)))
    result = xray.convert("RGBA")
    result.alpha_composite(colors)
    return result.convert("RGB")
