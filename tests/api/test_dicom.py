"""DICOM upload tests using small synthetic DICOM files (no real patient data)."""

import asyncio
import io
import struct
from pathlib import Path

import numpy as np
import pytest
from fastapi import HTTPException, UploadFile
from PIL import Image
from pydicom.dataset import Dataset, FileDataset, FileMetaDataset
from pydicom.uid import (
    DeflatedExplicitVRLittleEndian,
    ExplicitVRLittleEndian,
    JPEGBaseline8Bit,
    RLELossless,
    SecondaryCaptureImageStorage,
    generate_uid,
)

from src.api.config import MAX_IMAGE_WIDTH
from src.api.dicom import (
    DicomError,
    check_supported,
    dicom_to_png,
    looks_like_dicom,
    read_dicom,
    to_grayscale_uint8,
)
from src.api.uploads import read_upload

SAMPLE_DICOM = Path(__file__).resolve().parents[2] / "samples" / "sample-xray.dcm"


def make_dicom(
    pixels=None,
    photometric="MONOCHROME2",
    with_pixels=True,
    transfer_syntax=ExplicitVRLittleEndian,
    extra=(),
) -> bytes:
    if pixels is None:
        pixels = np.tile(np.arange(0, 4096, 16, dtype=np.uint16), (200, 1))  # 200 x 256 ramp
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = SecondaryCaptureImageStorage
    meta.MediaStorageSOPInstanceUID = generate_uid()
    meta.TransferSyntaxUID = transfer_syntax

    ds = FileDataset(None, {}, file_meta=meta, preamble=b"\0" * 128)
    ds.SOPClassUID = meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    ds.Modality = "DX"
    ds.PatientName = "Test^Patient"
    ds.PatientID = "SYNTH-0001"
    ds.PatientBirthDate = "19700101"
    ds.InstitutionName = "Synthetic Hospital"
    ds.AccessionNumber = "ACC123"
    ds.add_new(0x00091001, "LO", "private value")
    if with_pixels:
        ds.Rows, ds.Columns = pixels.shape
        ds.SamplesPerPixel = 1
        ds.PhotometricInterpretation = photometric
        ds.BitsAllocated = 16
        ds.BitsStored = 12
        ds.HighBit = 11
        ds.PixelRepresentation = 0
        ds.PixelData = pixels.tobytes()
    for tag, vr, value in extra:
        ds.add_new(tag, vr, value)

    buffer = io.BytesIO()
    ds.save_as(buffer, enforce_file_format=True)
    return buffer.getvalue()


def upload(data: bytes, filename: str) -> UploadFile:
    return UploadFile(file=io.BytesIO(data), filename=filename)


def test_detects_dicom_by_preamble_and_extension():
    assert looks_like_dicom(make_dicom(), "scan.bin")
    assert looks_like_dicom(b"no preamble", "scan.DCM")
    assert not looks_like_dicom(b"\x89PNG\r\n\x1a\n", "image.png")


def test_patient_identifiers_are_removed():
    ds = read_dicom(make_dicom())

    for keyword in ("PatientName", "PatientID", "PatientBirthDate", "InstitutionName"):
        assert keyword not in ds
    assert "AccessionNumber" not in ds
    assert (0x0009, 0x1001) not in ds
    assert ds.PatientIdentityRemoved == "YES"


def test_converted_png_contains_no_identifiers():
    png, image = dicom_to_png(make_dicom())

    assert png.startswith(b"\x89PNG")
    assert b"SYNTH-0001" not in png and b"Test^Patient" not in png
    assert image.mode == "L"
    assert image.size == (256, 200)


def test_pixels_are_scaled_to_full_8bit_range():
    gray = to_grayscale_uint8(read_dicom(make_dicom()))

    assert gray.dtype == np.uint8
    assert gray.min() == 0 and gray.max() == 255
    assert gray[0, 0] < gray[0, -1]  # ramp goes dark to bright


def test_monochrome1_is_inverted():
    normal = to_grayscale_uint8(read_dicom(make_dicom()))
    inverted = to_grayscale_uint8(read_dicom(make_dicom(photometric="MONOCHROME1")))

    np.testing.assert_array_equal(inverted, 255 - normal)


def test_dicom_without_pixels_is_rejected():
    with pytest.raises(DicomError):
        dicom_to_png(make_dicom(with_pixels=False))


def test_read_upload_converts_dicom_to_png():
    data, image = asyncio.run(read_upload(upload(make_dicom(), "chest.dcm")))

    assert data.startswith(b"\x89PNG")
    assert image.size == (256, 200)


def test_read_upload_rejects_broken_dicom():
    with pytest.raises(HTTPException) as error:
        asyncio.run(read_upload(upload(make_dicom(with_pixels=False), "empty.dcm")))

    assert error.value.status_code == 400


def test_read_upload_keeps_png_unchanged():
    buffer = io.BytesIO()
    Image.new("L", (64, 48), color=120).save(buffer, format="PNG")
    original = buffer.getvalue()

    data, image = asyncio.run(read_upload(upload(original, "xray.png")))

    assert data == original
    assert image.format == "PNG"


def test_bundled_sample_dicom_converts_without_identifiers():
    data = SAMPLE_DICOM.read_bytes()

    ds = read_dicom(data)
    for keyword in ("PatientName", "PatientID", "PatientBirthDate", "InstitutionName"):
        assert keyword not in ds

    _, image = dicom_to_png(data)
    assert image.mode == "L"
    assert image.size == (1022, 1098)


COMPRESSED_SYNTAXES = [DeflatedExplicitVRLittleEndian, RLELossless, JPEGBaseline8Bit]


@pytest.fixture
def no_dataset_parsing(monkeypatch):
    """Fail the test if pydicom parses (and so decompresses) the dataset."""

    def refuse(*args, **kwargs):
        raise AssertionError("the dataset was parsed before the transfer syntax was checked")

    monkeypatch.setattr("src.api.dicom.pydicom.dcmread", refuse)


@pytest.mark.parametrize("syntax", COMPRESSED_SYNTAXES)
def test_compressed_dicom_is_rejected_before_parsing(syntax, no_dataset_parsing):
    data = make_dicom(with_pixels=False, transfer_syntax=syntax)

    with pytest.raises(DicomError) as error:
        read_dicom(data)

    assert error.value.reason == "dicom_compressed"


@pytest.mark.parametrize("syntax", COMPRESSED_SYNTAXES)
def test_compressed_dicom_without_preamble_is_rejected(syntax, no_dataset_parsing):
    # pydicom also reads a file meta group at the very start of a file with no 'DICM' marker.
    data = make_dicom(with_pixels=False, transfer_syntax=syntax)[132:]

    with pytest.raises(HTTPException) as error:
        asyncio.run(read_upload(upload(data, "scan.dcm")))

    assert error.value.status_code == 400


@pytest.mark.parametrize(
    ("rows", "columns"),
    [
        (MAX_IMAGE_WIDTH + 1, 1),
        (1, MAX_IMAGE_WIDTH + 1),
        (4001, 4001),  # within width and height, above MAX_IMAGE_PIXELS
    ],
)
def test_dicom_size_matches_png_limits(rows, columns):
    ds = Dataset()
    ds.Rows, ds.Columns, ds.Modality = rows, columns, "DX"
    ds.PixelData = b""

    with pytest.raises(DicomError) as error:
        check_supported(ds)

    assert error.value.reason == "dicom_size"


def test_truncated_pixel_data_is_rejected():
    ds = Dataset()
    ds.Rows, ds.Columns, ds.Modality, ds.BitsAllocated = 10, 10, "DX", 16
    ds.PixelData = b"\0" * 100  # 16-bit pixels need 200 bytes

    with pytest.raises(DicomError) as error:
        check_supported(ds)

    assert error.value.reason == "dicom_invalid"


def test_malformed_header_value_is_a_400_not_a_500():
    # NumberOfFrames stored as text: pydicom writes and reads it, int() then fails.
    data = make_dicom(extra=[(0x00280008, "LO", "abc")])

    with pytest.raises(DicomError) as error:
        dicom_to_png(data)
    assert error.value.reason == "dicom_invalid"

    with pytest.raises(HTTPException) as http_error:
        asyncio.run(read_upload(upload(data, "chest.dcm")))
    assert http_error.value.status_code == 400


@pytest.mark.parametrize(
    "failure",
    [
        ValueError("bad"),
        TypeError("bad"),
        AttributeError("bad"),
        KeyError("bad"),
        IndexError("bad"),
        OverflowError("bad"),
        NotImplementedError("bad"),
        struct.error("bad"),
    ],
)
def test_any_conversion_failure_becomes_a_dicom_error(failure, monkeypatch):
    def broken(ds):
        raise failure

    monkeypatch.setattr("src.api.dicom.to_grayscale_uint8", broken)

    with pytest.raises(DicomError) as error:
        dicom_to_png(make_dicom())

    assert error.value.reason == "dicom_invalid"
    assert error.value.__cause__ is failure


def test_dicom_errors_keep_their_reason_and_memory_errors_are_not_hidden(monkeypatch):
    def rotated(ds):
        raise DicomError("Rotated DICOM images are not supported.", "dicom_orientation")

    monkeypatch.setattr("src.api.dicom.to_grayscale_uint8", rotated)
    with pytest.raises(DicomError) as error:
        dicom_to_png(make_dicom())
    assert error.value.reason == "dicom_orientation"

    def out_of_memory(ds):
        raise MemoryError

    monkeypatch.setattr("src.api.dicom.to_grayscale_uint8", out_of_memory)
    with pytest.raises(MemoryError):
        dicom_to_png(make_dicom())
