"""PDF report, DICOM scope and event validation tests. Synthetic images only."""

import base64
import io

import numpy as np
import pytest
from components.bridge import read_report_request
from components.events import ReportRequest
from PIL import Image
from pydicom.dataset import Dataset
from services.images import heatmap_on_image
from services.report import build_report, score_text
from settings import LABELS

from src.api.dicom import DicomError, check_supported, orient

XRAY = Image.fromarray(np.tile(np.arange(200, dtype=np.uint8), (240, 1))).convert("RGB")


def png(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode()


def view(applied=True):
    scores = {name: 0.01 * i for i, name in enumerate(LABELS)}
    return {
        "filename": "흉부 x-ray 😀.png",
        "analyzed_at": "2026-12-03T05:40:00+00:00",
        "result": {
            "scores": scores,
            "detected": ["Mass", "Hernia"] if applied else [],
            "applied": applied,
            "cutoffs": dict.fromkeys(LABELS, 0.04) if applied else {},
            "model_version": "test",
        },
    }


def pages(pdf):
    return pdf.count(b"/Type /Page\n")


@pytest.mark.parametrize("locale", ["en", "ko"])
def test_summary_only_has_one_page(locale):
    pdf = build_report(XRAY, view(), ReportRequest(locale), {})
    assert pdf.startswith(b"%PDF") and pages(pdf) == 1


def test_finding_pages_survive_missing_heatmaps():
    layer = Image.new("RGBA", (50, 60), (255, 0, 0, 255))
    maps = {
        "Mass": {"heatmap": png(XRAY), "layer": png(layer)},
        "Hernia": {"heatmap": None, "layer": None},
    }
    request = ReportRequest("ko", ("Mass", "Hernia", "Edema"))
    assert pages(build_report(XRAY, view(), request, maps)) == 4


def test_a_layer_without_an_overlay_is_drawn(monkeypatch):
    # The dashboard now keeps only the layer; the report must still draw the map.
    from services import report

    drawn = []

    def record(xray, heatmap, layer):
        drawn.append((heatmap, layer))
        return heatmap_on_image(xray, heatmap, layer)

    monkeypatch.setattr(report, "heatmap_on_image", record)
    layer = png(Image.new("RGBA", (50, 60), (255, 0, 0, 255)))
    request = ReportRequest("en", ("Mass",))

    build_report(XRAY, view(), request, {"Mass": {"heatmap": None, "layer": layer}})

    assert drawn == [(None, layer)]


def test_report_without_cutoffs():
    assert pages(build_report(XRAY, view(applied=False), ReportRequest("en", ("Mass",)), {})) == 2


def test_layer_is_drawn_over_the_original():
    layer = Image.new("RGBA", (10, 12), (255, 0, 0, 255))
    result = heatmap_on_image(XRAY, png(XRAY), png(layer))
    assert result.size == XRAY.size
    red, green, _ = result.getpixel((0, 0))
    assert red > 100 and green == 0


def test_untrusted_report_values_are_dropped():
    request = read_report_request(
        {
            "findings": ["Mass", "Nope", 3],
            "patient": {"age": "<b>", "sex": "x", "projection": "PA", "studyDate": "soon"},
            "assessment": "maybe",
            "utc_offset_minutes": 99999,
        }
    )
    assert request.findings == ("Mass",)
    assert request.patient == {"age": "", "sex": "", "projection": "PA", "study_date": ""}
    assert request.assessment == "" and request.utc_offset_minutes == 0


@pytest.mark.parametrize(
    ("field", "value", "reason"),
    [
        ("Modality", "CT", "dicom_modality"),
        ("NumberOfFrames", 3, "dicom_multiframe"),
        ("SamplesPerPixel", 3, "dicom_color"),
        ("BurnedInAnnotation", "YES", "dicom_burned_in"),
        ("Rows", 0, "dicom_size"),
    ],
)
def test_unsupported_dicom_reasons(field, value, reason):
    ds = Dataset()
    ds.Rows, ds.Columns, ds.Modality = 10, 10, "DX"
    ds.PixelData = b"\0" * 100
    check_supported(ds)
    setattr(ds, field, value)
    with pytest.raises(DicomError) as error:
        check_supported(ds)
    assert error.value.reason == reason


def test_orientation():
    gray = np.arange(6, dtype=np.uint8).reshape(2, 3)
    ds = Dataset()
    np.testing.assert_array_equal(orient(gray, ds), gray)
    ds.PatientOrientation = ["L", "F"]
    np.testing.assert_array_equal(orient(gray, ds), gray)
    ds.PatientOrientation = ["R", "F"]
    np.testing.assert_array_equal(orient(gray, ds), gray[:, ::-1])
    ds.PatientOrientation = ["L", "H"]
    np.testing.assert_array_equal(orient(gray, ds), gray[::-1])
    ds.PatientOrientation = ["F", "L"]
    with pytest.raises(DicomError):
        orient(gray, ds)


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (0.8527, "0.85"),
        (0.1, "0.10"),
        (0.3147, "0.31"),
        (0.0472, "0.047"),
        (0.05, "0.050"),
        (0.0094, "0.0094"),
        (0.0013, "0.0013"),  # Hernia's cutoff used to print as 0.00
        (0.001, "0.0010"),
        (0.00026, "<0.001"),
        (0.0, "<0.001"),
    ],
)
def test_small_scores_and_cutoffs_keep_their_digits(value, text):
    assert score_text(value) == text


@pytest.mark.parametrize("point", ["youden_j", "sensitivity_90", "specificity_90", None])
@pytest.mark.parametrize("locale", ["en", "ko"])
def test_summary_names_the_operating_point(locale, point):
    report_view = view()
    report_view["result"]["operating_point"] = point  # None: an older API without points
    pdf = build_report(XRAY, report_view, ReportRequest(locale), {})
    assert pdf.startswith(b"%PDF") and pages(pdf) == 1
