from src.api import uptime


def test_uptime_is_fetched_once_per_minute(monkeypatch):
    calls = []
    now = [1000.0]

    def fake_fetch():
        calls.append(now[0])
        return {"status": "up"}

    monkeypatch.setattr(uptime, "_cache", None)
    monkeypatch.setattr(uptime, "fetch_uptime", fake_fetch)
    monkeypatch.setattr(uptime, "monotonic", lambda: now[0])

    assert uptime.get_uptime() == {"status": "up"}
    assert uptime.get_uptime() == {"status": "up"}
    assert len(calls) == 1

    now[0] += uptime.CACHE_SECONDS
    uptime.get_uptime()
    assert len(calls) == 2
