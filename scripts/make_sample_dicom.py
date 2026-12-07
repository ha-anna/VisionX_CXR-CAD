"""Create a synthetic DICOM sample from the bundled sample X-ray.

The pixels are the PNG sample's; only the format and header are new. The patient details are
obviously fake and exist to show that VisionX removes identifiers.

Usage: python scripts/make_sample_dicom.py
"""

from pathlib import Path

import numpy as np
from PIL import Image
from pydicom.dataset import FileDataset, FileMetaDataset
from pydicom.uid import (
    DigitalXRayImageStorageForPresentation,
    ExplicitVRLittleEndian,
    generate_uid,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "dashboard" / "components" / "viewer" / "assets" / "sample-xray.png"
TARGET = ROOT / "samples" / "sample-xray.dcm"


def main() -> None:
    gray = np.asarray(Image.open(SOURCE).convert("L"), dtype=np.uint16)
    pixels = gray * 16  # 8-bit to a 12-bit range (0-4080), like a real detector

    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = DigitalXRayImageStorageForPresentation
    meta.MediaStorageSOPInstanceUID = generate_uid()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian

    ds = FileDataset(None, {}, file_meta=meta, preamble=b"\0" * 128)
    ds.SOPClassUID = meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    ds.StudyInstanceUID = generate_uid()
    ds.SeriesInstanceUID = generate_uid()

    ds.Modality = "DX"
    ds.StudyDate = "20261201"
    ds.PatientName = "SYNTHETIC^SAMPLE"
    ds.PatientID = "VISIONX-SAMPLE-0001"
    ds.PatientBirthDate = "19700101"
    ds.InstitutionName = "VisionX synthetic sample"
    ds.PatientOrientation = ["L", "F"]  # frontal, head up: displayed as stored
    ds.BurnedInAnnotation = "NO"

    ds.Rows, ds.Columns = pixels.shape
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.BitsAllocated = 16
    ds.BitsStored = 12
    ds.HighBit = 11
    ds.PixelRepresentation = 0
    ds.WindowCenter = 2048
    ds.WindowWidth = 4096
    ds.PixelData = pixels.astype("<u2").tobytes()

    TARGET.parent.mkdir(exist_ok=True)
    ds.save_as(TARGET, enforce_file_format=True)
    print(f"Wrote {TARGET.relative_to(ROOT)} ({TARGET.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
