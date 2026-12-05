"""Report building waits for the rate limit instead of leaving heatmaps out of the PDF."""

from types import SimpleNamespace

import pytest
import requests
import state
from components.events import ReportRequest

MAP = {"heatmap": None, "layer": "LAYER"}


def refused(status, retry_after=None):
    response = requests.Response()
    response.status_code = status
    if retry_after is not None:
        response.headers["Retry-After"] = retry_after
    return requests.HTTPError(response=response)


@pytest.fixture
def session(monkeypatch):
    session_state = {
        "viewer_maps": {},
        "viewer_upload": (b"png", "x.png", "image/png"),
        "viewer_report_request": ReportRequest("en", ("Mass", "Edema")),
    }
    sleeps = []
    monkeypatch.setattr(state, "st", SimpleNamespace(session_state=session_state))
    monkeypatch.setattr(state.time, "sleep", sleeps.append)
    return session_state, sleeps


def gradcam_answers(monkeypatch, *answers):
    """Make each Grad-CAM request return or raise the next answer; return the names asked."""
    asked = []

    def fake(raw, filename, mime, name, **kwargs):
        answer = answers[len(asked)]
        asked.append(name)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(state, "gradcam_request", fake)
    return asked


def building():
    return {"report": {"status": "building", "done": 0, "total": 3}}


@pytest.mark.parametrize(
    ("refusal", "wait"),
    [(refused(429, "5"), 5.0), (refused(503, "10"), 10.0)],  # rate limited; model busy
)
def test_a_refused_heatmap_is_fetched_again_after_the_wait(session, monkeypatch, refusal, wait):
    session_state, sleeps = session
    asked = gradcam_answers(monkeypatch, refusal, MAP)
    view = building()

    state.advance_report(view)
    assert view["report"]["done"] == 0
    assert sleeps == [wait]

    state.advance_report(view)
    assert view["report"]["done"] == 1
    assert asked == ["Mass", "Mass"]
    assert session_state["viewer_maps"]["Mass"] == MAP


def test_waits_are_capped(session, monkeypatch):
    _, sleeps = session
    gradcam_answers(monkeypatch, refused(429, "600"), MAP)

    state.advance_report(building())

    assert sleeps == [state.REPORT_MAX_WAIT_SECONDS]


def test_a_missing_retry_after_still_waits_a_moment(session, monkeypatch):
    _, sleeps = session
    gradcam_answers(monkeypatch, refused(429), MAP)

    state.advance_report(building())

    assert sleeps == [1.0]


def test_the_report_moves_on_after_a_few_refusals(session, monkeypatch):
    session_state, sleeps = session
    refusals = [refused(429, "2")] * (state.REPORT_MAP_RETRIES + 1)
    asked = gradcam_answers(monkeypatch, *refusals, MAP)
    view = building()

    for _ in range(state.REPORT_MAP_RETRIES + 1):
        state.advance_report(view)

    assert view["report"]["done"] == 1  # Mass is left without a heatmap
    assert "Mass" not in session_state["viewer_maps"]
    assert len(sleeps) == state.REPORT_MAP_RETRIES

    state.advance_report(view)  # the next finding starts with a fresh count
    assert view["report"]["done"] == 2
    assert asked[-1] == "Edema"


def test_other_failures_are_not_retried(session, monkeypatch):
    _, sleeps = session
    asked = gradcam_answers(monkeypatch, refused(400))
    view = building()

    state.advance_report(view)

    assert view["report"]["done"] == 1
    assert sleeps == []
    assert asked == ["Mass"]


def test_the_viewer_still_shows_why_a_map_failed(session, monkeypatch):
    gradcam_answers(monkeypatch, refused(429, "5"))
    view = {"selected": "Mass"}

    state.load_map(view)

    assert view["map_status"] == "error"
    assert view["map_error"] == "rate_limited"
