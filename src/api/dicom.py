"""DICOM upload support: remove patient identifiers and convert pixels to an 8-bit image."""

import io

import numpy as np
import pydicom
from PIL import Image
from pydicom.dataset import Dataset
from pydicom.errors import InvalidDicomError
from pydicom.filereader import _read_file_meta_info, read_preamble
from pydicom.pixels import apply_modality_lut, apply_voi_lut
from pydicom.uid import ExplicitVRBigEndian, ExplicitVRLittleEndian, ImplicitVRLittleEndian

from src.api.config import MAX_IMAGE_HEIGHT, MAX_IMAGE_PIXELS, MAX_IMAGE_WIDTH

# Attributes that identify the patient or the visit. Removed before any further processing.
IDENTIFYING_KEYWORDS = (
    "PatientName",
    "PatientID",
    "PatientBirthDate",
    "PatientBirthTime",
    "OtherPatientIDs",
    "OtherPatientIDsSequence",
    "OtherPatientNames",
    "PatientBirthName",
    "PatientMotherBirthName",
    "PatientAddress",
    "PatientTelephoneNumbers",
    "MilitaryRank",
    "MedicalRecordLocator",
    "IssuerOfPatientID",
    "AccessionNumber",
    "ReferringPhysicianName",
    "PerformingPhysicianName",
    "OperatorsName",
    "InstitutionName",
    "InstitutionAddress",
    "StudyID",
)


# Plain X-ray modalities. Files without a modality are accepted.
SUPPORTED_MODALITIES = {"", "CR", "DX", "RG", "OT"}

# Only uncompressed pixel data. Compressed transfer syntaxes (deflate, RLE, JPEG, ...) can expand
# a small upload into gigabytes inside pydicom before any size check runs, so they are refused
# from the file meta header alone.
UNCOMPRESSED_SYNTAXES = {ImplicitVRLittleEndian, ExplicitVRLittleEndian, ExplicitVRBigEndian}


class DicomError(ValueError):
    """The upload is DICOM but cannot be used.

    ``reason`` is a stable code the dashboard translates for the user.
    """

    def __init__(self, message: str, reason: str = "dicom_invalid"):
        super().__init__(message)
        self.reason = reason


def check_supported(ds: Dataset) -> None:
    """Reject studies outside the supported scope: one frontal-style plain X-ray image."""
    if "PixelData" not in ds:
        raise DicomError("DICOM file has no image data.", "dicom_no_image")
    modality = str(getattr(ds, "Modality", "") or "").strip().upper()
    if modality not in SUPPORTED_MODALITIES:
        raise DicomError("Only chest X-ray DICOM files are supported.", "dicom_modality")
    if int(getattr(ds, "NumberOfFrames", 1) or 1) > 1:
        raise DicomError("Multi-frame DICOM files are not supported.", "dicom_multiframe")
    if int(getattr(ds, "SamplesPerPixel", 1) or 1) != 1:
        raise DicomError("Color DICOM files are not supported.", "dicom_color")
    if str(getattr(ds, "BurnedInAnnotation", "") or "").strip().upper() == "YES":
        raise DicomError("The image may contain printed patient details.", "dicom_burned_in")
    rows, columns = int(getattr(ds, "Rows", 0) or 0), int(getattr(ds, "Columns", 0) or 0)
    # Same limits as PNG and JPEG uploads (src/api/config.py).
    if (
        rows <= 0
        or columns <= 0
        or rows > MAX_IMAGE_HEIGHT
        or columns > MAX_IMAGE_WIDTH
        or rows * columns > MAX_IMAGE_PIXELS
    ):
        raise DicomError("DICOM image size is not supported.", "dicom_size")
    # Uncompressed pixels must all be present in the file.
    bits = int(getattr(ds, "BitsAllocated", 0) or 0)
    if bits and len(ds.PixelData) < (rows * columns * bits + 7) // 8:
        raise DicomError("DICOM image data is incomplete.")


def orient(gray: np.ndarray, ds: Dataset) -> np.ndarray:
    """Show frontal images the usual way: head up, patient's left on the viewer's right.

    Images without orientation data and lateral views keep their stored layout.
    """
    values = ds.get("PatientOrientation") or []
    if isinstance(values, str) or len(values) != 2:
        return gray
    across, down = (str(value).strip().upper()[:1] for value in values)
    if across in {"H", "F"}:
        raise DicomError("Rotated DICOM images are not supported.", "dicom_orientation")
    if down == "H":
        gray = np.flipud(gray)
    if across == "R":
        gray = np.fliplr(gray)
    return gray


def looks_like_dicom(data: bytes, filename: str | None = None) -> bool:
    """DICOM Part 10 files have 'DICM' after a 128-byte preamble."""
    if len(data) >= 132 and data[128:132] == b"DICM":
        return True
    return bool(filename) and str(filename).lower().endswith((".dcm", ".dicom"))


def remove_identifiers(ds: Dataset) -> Dataset:
    """Delete patient identifiers and private tags in place and return the dataset."""
    for keyword in IDENTIFYING_KEYWORDS:
        if keyword in ds:
            delattr(ds, keyword)
    ds.remove_private_tags()
    ds.PatientIdentityRemoved = "YES"
    return ds


def check_transfer_syntax(data: bytes) -> None:
    """Refuse compressed DICOM using only the file meta header, before the dataset is parsed.

    Files without the 'DICM' marker are checked too: pydicom still reads a file meta group at
    the start of such files and would decompress the dataset it describes.
    """
    fp = io.BytesIO(data)
    try:
        read_preamble(fp, True)  # without the 'DICM' marker this rewinds to the start
        meta = _read_file_meta_info(fp)
    except Exception as exc:  # pydicom raises several types for malformed headers
        raise DicomError("File is not a valid DICOM file.") from exc

    syntax = meta.get("TransferSyntaxUID")
    if syntax is not None and syntax not in UNCOMPRESSED_SYNTAXES:
        raise DicomError(
            "This DICOM encoding is not supported. Use uncompressed DICOM.", "dicom_compressed"
        )


def read_dicom(data: bytes) -> Dataset:
    """Parse DICOM bytes and return the dataset with identifiers already removed."""
    check_transfer_syntax(data)
    try:
        ds = pydicom.dcmread(io.BytesIO(data), force=True)
    except (InvalidDicomError, EOFError, OSError, ValueError, TypeError) as exc:
        raise DicomError("File is not a valid DICOM file.") from exc
    if not ds:
        raise DicomError("File is not a valid DICOM file.")
    return remove_identifiers(ds)


def to_grayscale_uint8(ds: Dataset) -> np.ndarray:
    """Convert DICOM pixel data to a display-ready 8-bit grayscale array."""
    check_supported(ds)
    try:
        pixels = ds.pixel_array
    except Exception as exc:  # compressed files are refused earlier, so the data is broken
        raise DicomError("DICOM image data could not be read.") from exc

    gray = apply_modality_lut(pixels, ds)
    if "WindowCenter" in ds or "VOILUTSequence" in ds:
        gray = apply_voi_lut(gray, ds)
    gray = np.asarray(gray, dtype=np.float32)
    if str(getattr(ds, "PhotometricInterpretation", "")).strip() == "MONOCHROME1":
        gray = gray.max() - gray

    if gray.ndim != 2:
        raise DicomError("DICOM image must be a single 2D image.")
    low, high = float(gray.min()), float(gray.max())
    if not np.isfinite([low, high]).all():
        raise DicomError("DICOM image contains invalid values.")
    if high <= low:
        return np.zeros(gray.shape, dtype=np.uint8)
    return orient(np.round((gray - low) / (high - low) * 255).astype(np.uint8), ds)


def dicom_to_png(data: bytes) -> tuple[bytes, Image.Image]:
    """Return de-identified PNG bytes and the matching PIL image for a DICOM upload.

    Every failure is a DicomError, so callers answer 400 rather than 500. Malformed header
    values (a non-numeric Rows, a broken window centre) surface from pydicom and numpy as
    many exception types, at whichever line first reads them.
    """
    try:
        gray = to_grayscale_uint8(read_dicom(data))
    except (DicomError, MemoryError):
        raise
    except Exception as exc:
        raise DicomError("File is not a valid DICOM file.") from exc
    image = Image.fromarray(np.ascontiguousarray(gray))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue(), image
