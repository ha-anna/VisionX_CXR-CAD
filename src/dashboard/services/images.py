import base64
import io

from PIL import Image
from settings import MAX_BYTES, MAX_DICOM_BYTES

from src.api.dicom import dicom_to_png, looks_like_dicom

# Neutral name: hospital file names often contain the patient's name or number.
DICOM_NAME = "DICOM X-ray"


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

        image.load()

        return image.convert("RGB")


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
