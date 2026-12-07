import time
from threading import Event, Thread

from src.api import uptime


def test_slow_uptimerobot_does_not_hold_up_other_requests(client, monkeypatch):
    started, release = Event(), Event()
    calls = []

    def slow_fetch():
        calls.append(1)
        started.set()
        assert release.wait(timeout=10)
        return {"status": "up", "uptime": 100.0, "days": []}

    monkeypatch.setattr(uptime, "_cache", None)
    monkeypatch.setattr(uptime, "_failed_at", None)
    monkeypatch.setattr(uptime, "_refreshing", False)
    monkeypatch.setattr(uptime, "fetch_uptime", slow_fetch)

    first = []
    worker = Thread(target=lambda: first.append(client.get("/uptime")))
    worker.start()

    try:
        assert started.wait(timeout=5)

        began = time.monotonic()
        for _ in range(50):  # neither waits for UptimeRobot nor calls it again
            assert client.get("/uptime").status_code == 503
        assert client.get("/health").status_code == 200
        assert time.monotonic() - began < 5
        assert len(calls) == 1
    finally:
        release.set()
        worker.join(timeout=10)

    assert first[0].status_code == 200
    assert client.get("/uptime").json()["status"] == "up"
