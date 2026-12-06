"""Switching operating points in the dashboard: cutoffs and flags change without a new request."""

from types import SimpleNamespace

import pytest
import state
from components.bridge import read_operating_point
from components.events import OperatingPointSelection
from services import api_client
from settings import LABELS, OPERATING_POINTS

from src.api.schemas import OPERATING_POINTS as API_OPERATING_POINTS

SCORES = {"Mass": 0.20, "Hernia": 0.002, "Effusion": 0.40}
POINTS = {
    "youden_j": {"Mass": 0.09, "Hernia": 0.0013, "Effusion": 0.31},
    "sensitivity_90": {"Mass": 0.05, "Hernia": 0.0005, "Effusion": 0.17},
    "specificity_90": {"Mass": 0.20, "Hernia": 0.0024, "Effusion": 0.55},
}


def done_view():
    return {
        "phase": "done",
        "image_id": "study-1",
        "result": {
            "scores": dict(SCORES),
            "detected": ["Mass", "Hernia", "Effusion"],
            "applied": True,
            "cutoffs": POINTS["youden_j"],
            "operating_point": "youden_j",
            "operating_points": POINTS,
        },
    }


@pytest.fixture
def session(monkeypatch):
    session_state = {"viewer_upload": (b"png", "x.png", "image/png")}
    monkeypatch.setattr(state, "st", SimpleNamespace(session_state=session_state))
    return session_state


def test_dashboard_and_api_name_the_same_operating_points():
    assert set(OPERATING_POINTS) == set(API_OPERATING_POINTS)


def test_switching_recomputes_the_flags_from_the_scores(session):
    view = done_view()

    state.set_operating_point(view, "specificity_90")
    assert view["result"]["cutoffs"] == POINTS["specificity_90"]
    assert view["result"]["detected"] == ["Mass"]  # 0.20 meets 0.20; the others fall short

    state.set_operating_point(view, "sensitivity_90")
    assert view["result"]["detected"] == ["Mass", "Hernia", "Effusion"]
    assert view["result"]["operating_point"] == "sensitivity_90"
    assert session["viewer_operating_point"] == "sensitivity_90"


def api_answer(**changes):
    """What services.api_client.prediction_request returns for the scores above."""
    answer = {
        "model_version": "test",
        "predictions": dict(SCORES),
        "detected_diseases": ["Mass", "Hernia", "Effusion"],
        "top1_disease": "Effusion",
        "gradcam_heatmap": None,
        "inference_time_ms": 300.0,
        "thresholds_applied": True,
        "cutoffs": POINTS["youden_j"],
        "operating_point": "youden_j",
        "operating_points": POINTS,
        "image_id": "abc",
    }
    return {**answer, **changes}


def test_the_chosen_operating_point_carries_over_to_the_next_image(session, monkeypatch):
    session["viewer_operating_point"] = "specificity_90"
    monkeypatch.setattr(state, "prediction_request", lambda *args: api_answer())
    view = {"phase": "analyzing", "image_id": "study-2"}

    state.analyze(view)

    assert view["result"]["operating_point"] == "specificity_90"
    assert view["result"]["detected"] == ["Mass"]


def test_an_older_api_without_operating_points_still_works(session, monkeypatch):
    older = api_answer(operating_point=None, operating_points={})
    monkeypatch.setattr(state, "prediction_request", lambda *args: older)
    view = {"phase": "analyzing", "image_id": "study-3"}

    state.analyze(view)

    assert view["result"]["operating_points"] == {}
    assert view["result"]["operating_point"] is None
    assert view["result"]["detected"] == ["Mass", "Hernia", "Effusion"]


@pytest.mark.parametrize(
    ("event", "expected"),
    [
        (
            {"point": "specificity_90", "image_id": "study-1"},
            OperatingPointSelection("specificity_90"),
        ),
        ({"point": "specificity_90", "image_id": "another-study"}, None),
        ({"point": "sensitivity_99", "image_id": "study-1"}, None),
        ({"point": None, "image_id": "study-1"}, None),
    ],
)
def test_only_offered_operating_points_of_the_current_study_are_accepted(event, expected):
    assert read_operating_point(event, done_view()) == expected


def test_no_switch_before_the_analysis_is_done():
    view = {**done_view(), "phase": "analyzing"}
    assert read_operating_point({"point": "youden_j", "image_id": "study-1"}, view) is None


def full_points():
    return {point: dict.fromkeys(LABELS, 0.2) for point in OPERATING_POINTS}


def response_body(**changes):
    """A /predict body as the API sends it."""
    scores = dict.fromkeys(LABELS, 0.1)
    body = {
        "model_version": "test",
        "scores": scores,
        "detected_diseases": [],
        "top1": {"name": LABELS[0], "score": 0.1, "detected": False},
        "heatmap_base64": None,
        "inference_time_ms": 300.0,
        "thresholds_applied": True,
        "cutoffs": dict.fromkeys(LABELS, 0.2),
        "operating_point": "youden_j",
        "operating_points": full_points(),
        "image_id": "abc",
    }
    return {**body, **changes}


class Response:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


def predict_with(monkeypatch, body):
    monkeypatch.setattr(api_client, "DASHBOARD_API_KEY", "")
    monkeypatch.setattr(api_client.SESSION, "post", lambda *args, **kwargs: Response(body))
    return api_client.prediction_request(b"png", "x.png", "image/png")


def test_the_api_client_passes_operating_points_on(monkeypatch):
    result = predict_with(monkeypatch, response_body())

    assert result["operating_point"] == "youden_j"
    assert result["operating_points"] == full_points()


@pytest.mark.parametrize(
    "changes",
    [
        {"operating_points": {"sensitivity_99": dict.fromkeys(LABELS, 0.2)}},  # unknown point
        {"operating_points": {"youden_j": {"Mass": 0.2}}},  # not every label
        {"operating_points": {"youden_j": dict.fromkeys(LABELS, 1.5)}},  # not a probability
        # The named operating point is not among the ones sent.
        {
            "operating_point": "specificity_90",
            "operating_points": {"youden_j": full_points()["youden_j"]},
        },
        {"operating_point": None},  # points without saying which one was applied
    ],
)
def test_the_api_client_rejects_invalid_operating_points(monkeypatch, changes):
    with pytest.raises(ValueError):
        predict_with(monkeypatch, response_body(**changes))
