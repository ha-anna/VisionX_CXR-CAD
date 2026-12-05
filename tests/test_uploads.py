import io
import threading
import time

import anyio
import pytest
from fastapi import HTTPException, UploadFile
from PIL import Image

from src.api import uploads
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


@pytest.mark.anyio
async def test_decoding_runs_off_the_event_loop(monkeypatch):
    loop_thread = threading.get_ident()
    decode_threads = []

    def record_thread(data, filename):
        decode_threads.append(threading.get_ident())
        return data, None

    monkeypatch.setattr(uploads, "decode_upload", record_thread)

    await read_upload(make_upload())

    assert decode_threads and decode_threads[0] != loop_thread


@pytest.mark.anyio
async def test_event_loop_keeps_running_while_an_upload_decodes(monkeypatch):
    def slow_decode(data, filename):
        time.sleep(0.3)
        return data, None

    monkeypatch.setattr(uploads, "decode_upload", slow_decode)
    ticks = 0

    async def tick():
        nonlocal ticks
        while True:
            await anyio.sleep(0.01)
            ticks += 1

    async with anyio.create_task_group() as group:
        group.start_soon(tick)
        await read_upload(make_upload())
        group.cancel_scope.cancel()

    assert ticks >= 10  # a blocked loop would not tick at all during the 0.3 s decode


@pytest.mark.anyio
async def test_limiter_caps_parallel_decodes(monkeypatch):
    lock = threading.Lock()
    active = peak = 0

    def slow_decode(data, filename):
        nonlocal active, peak
        with lock:
            active += 1
            peak = max(peak, active)
        time.sleep(0.05)
        with lock:
            active -= 1
        return data, None

    monkeypatch.setattr(uploads, "decode_upload", slow_decode)
    limiter = anyio.CapacityLimiter(2)

    async with anyio.create_task_group() as group:
        for _ in range(6):
            group.start_soon(read_upload, make_upload(), limiter)

    assert peak == 2
