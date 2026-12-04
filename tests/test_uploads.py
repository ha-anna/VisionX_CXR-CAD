import io

import pytest
from fastapi import HTTPException, UploadFile
from PIL import Image

from src.api.config import MAX_UPLOAD_BYTES
from src.api.uploads import read_upload


def make_upload(
    image_format="PNG",
    size=(256, 256),
):
    buffer = io.BytesIO()

    Image.new("RGB", size).save(
        buffer,
        format=image_format,
    )

    buffer.seek(0)

    return UploadFile(
        file=buffer,
        filename=f"test.{image_format.lower()}",
    )


@pytest.mark.anyio
@pytest.mark.parametrize("image_format", ["PNG", "JPEG"])
async def test_valid_image(image_format):
    upload = make_upload(image_format)

    data, image = await read_upload(upload)

    assert len(data) > 0
    assert image.format == image_format
    assert image.size == (256, 256)


@pytest.mark.anyio
async def test_oversized_file():
    upload = UploadFile(
        file=io.BytesIO(b"x" * (MAX_UPLOAD_BYTES + 1)),
        filename="large.png",
    )

    with pytest.raises(HTTPException) as exc:
        await read_upload(upload)

    assert exc.value.status_code == 413


@pytest.mark.anyio
async def test_unsupported_format():
    upload = make_upload("GIF")

    with pytest.raises(HTTPException) as exc:
        await read_upload(upload)

    assert exc.value.status_code == 415


@pytest.mark.anyio
async def test_invalid_image():
    upload = UploadFile(
        file=io.BytesIO(b"not an image"),
        filename="invalid.png",
    )

    with pytest.raises(HTTPException) as exc:
        await read_upload(upload)

    assert exc.value.status_code == 400


@pytest.mark.anyio
@pytest.mark.parametrize(
    "size",
    [
        (8193, 100),
        (100, 8193),
        (4096, 4096),
    ],
)
async def test_oversized_dimensions(size):
    upload = make_upload(size=size)

    with pytest.raises(HTTPException) as exc:
        await read_upload(upload)

    assert exc.value.status_code == 413
