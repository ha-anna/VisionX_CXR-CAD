from datetime import date, timedelta

from components.bridge import valid_study_date


def test_study_date_keeps_today_and_past():
    today = date.today()
    assert valid_study_date(today.isoformat()) == today.isoformat()
    assert valid_study_date("2024-03-01") == "2024-03-01"


def test_study_date_rejects_future_impossible_and_wrong_format():
    assert valid_study_date((date.today() + timedelta(days=30)).isoformat()) == ""
    assert valid_study_date("2026-02-30") == ""
    assert valid_study_date("05/12/2026") == ""
    assert valid_study_date("") == ""
