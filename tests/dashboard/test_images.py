import base64
import io
from types import SimpleNamespace

import numpy as np
import pytest
import state
from components.events import ImageSelection
from PIL import Image, ImageFile
from services.images import (
    DICOM_NAME,
    PREVIEW_MAX_BYTES,
    PREVIEW_MAX_SIDE,
    ImageTooLarge,
    decode_image,
    dicom_as_png,
    looks_colored,
    preview_url,
)
from settings import SAMPLE_DICOM, SAMPLE_IMAGE


def png(size, noise=False):
    if noise:
        pixels = np.random.default_rng(0).integers(0, 256, (size[1], size[0]), dtype=np.uint8)
        image = Image.fromarray(pixels)
    else:
        image = Image.new("L", size, color=90)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def decoded_url(url):
    header, encoded = url.split(",", 1)
    return header, Image.open(io.BytesIO(base64.b64decode(encoded)))


@pytest.mark.parametrize("size", [(8193, 1), (1, 8193), (4001, 4001)])
def test_oversized_images_are_rejected_before_decoding(size, monkeypatch):
    data = png(size)

    def refuse(self):
        raise AssertionError("pixels were decoded before the size check")

    monkeypatch.setattr(ImageFile.ImageFile, "load", refuse)

    with pytest.raises(ImageTooLarge):
        decode_image(data)


def test_images_within_the_limits_decode():
    assert decode_image(png((4000, 4000))).size == (4000, 4000)


def test_small_upload_is_shown_as_is():
    data = png((1022, 1098))

    url = preview_url(data, decode_image(data), "image/png")

    assert url == "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def test_large_upload_is_shown_as_a_smaller_jpeg():
    data = png((3000, 1500))

    header, preview = decoded_url(preview_url(data, decode_image(data), "image/png"))

    assert header == "data:image/jpeg;base64"
    assert preview.size == (PREVIEW_MAX_SIDE, PREVIEW_MAX_SIDE // 2)


def test_heavy_upload_is_reencoded_at_its_own_size():
    data = png((1500, 1500), noise=True)
    assert len(data) > PREVIEW_MAX_BYTES

    header, preview = decoded_url(preview_url(data, decode_image(data), "image/png"))

    assert header == "data:image/jpeg;base64"
    assert preview.size == (1500, 1500)


@pytest.fixture
def session(monkeypatch):
    session_state = {"viewer_state": {"phase": "empty"}}
    monkeypatch.setattr(state, "st", SimpleNamespace(session_state=session_state))
    return session_state


def test_load_image_reports_too_many_pixels(session):
    state.load_image(ImageSelection("huge.png", png((8193, 10))))

    assert session["viewer_state"]["upload_problem"]["reason"] == "too_many_pixels"
    assert "viewer_upload" not in session


def test_load_image_keeps_the_original_for_the_api(session):
    data = png((3000, 1500))

    state.load_image(ImageSelection("chest.png", data))

    view = session["viewer_state"]
    assert view["image_url"].startswith("data:image/jpeg;base64,")
    assert (view["width"], view["height"]) == (3000, 1500)  # the original's size, for layout
    assert session["viewer_upload"] == (data, "chest.png", "image/png")


def test_grayscale_xray_is_not_flagged_as_color():
    gray = Image.fromarray(np.random.default_rng(1).integers(0, 256, (300, 300), dtype=np.uint8))

    assert not looks_colored(gray.convert("RGB"))


def test_slightly_tinted_xray_is_not_flagged_as_color():
    pixels = np.random.default_rng(2).integers(0, 230, (300, 300), dtype=np.uint8)
    tinted = np.stack([pixels, pixels + 10, pixels + 20], axis=2).astype(np.uint8)

    assert not looks_colored(Image.fromarray(tinted, "RGB"))


def test_color_photo_is_flagged():
    photo = np.random.default_rng(3).integers(0, 256, (300, 300, 3), dtype=np.uint8)

    assert looks_colored(Image.fromarray(photo, "RGB"))


def test_load_image_marks_color_uploads(session):
    buffer = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 40, 40)).save(buffer, format="PNG")

    state.load_image(ImageSelection("photo.png", buffer.getvalue()))
    assert session["viewer_state"]["colored"] is True

    state.load_image(ImageSelection("chest.png", png((64, 64))))
    assert session["viewer_state"]["colored"] is False


def test_dicom_sample_previews_as_the_png_sample():
    """The viewer shows the preloaded PNG sample while the DICOM sample converts."""
    converted = Image.open(io.BytesIO(dicom_as_png(SAMPLE_DICOM.read_bytes())))
    original = Image.open(SAMPLE_IMAGE)

    assert converted.size == original.size
    assert np.array_equal(np.asarray(converted.convert("L")), np.asarray(original.convert("L")))

    viewer = (SAMPLE_IMAGE.parents[1] / "viewer.js").read_text(encoding="utf-8")
    assert f'dicom: "{DICOM_NAME}"' in viewer
