import threading

import anyio
import pytest

from src.api import uptime

RESULT = {"status": "up"}


@pytest.fixture
def clock(monkeypatch):
    """Fresh module state and a clock the test moves by hand."""
    now = [1000.0]
    monkeypatch.setattr(uptime, "_cache", None)
    monkeypatch.setattr(uptime, "_failed_at", None)
    monkeypatch.setattr(uptime, "_refreshing", False)
    monkeypatch.setattr(uptime, "monotonic", lambda: now[0])
    return now


def fetch_returning(monkeypatch, *outcomes):
    """Make fetch_uptime return or raise each outcome in turn; return the list of calls."""
    calls = []

    def fake_fetch():
        outcome = outcomes[len(calls)]
        calls.append(outcome)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(uptime, "fetch_uptime", fake_fetch)
    return calls


@pytest.mark.anyio
async def test_uptime_is_fetched_once_per_minute(clock, monkeypatch):
    calls = fetch_returning(monkeypatch, RESULT, RESULT)

    assert await uptime.get_uptime() == RESULT
    assert await uptime.get_uptime() == RESULT
    assert len(calls) == 1

    clock[0] += uptime.CACHE_SECONDS
    await uptime.get_uptime()
    assert len(calls) == 2


@pytest.mark.anyio
async def test_failure_serves_the_last_result_and_backs_off(clock, monkeypatch):
    calls = fetch_returning(monkeypatch, RESULT, OSError("timed out"), RESULT)
    await uptime.get_uptime()

    clock[0] += uptime.CACHE_SECONDS
    assert await uptime.get_uptime() == RESULT  # refresh failed: previous result
    assert len(calls) == 2

    clock[0] += uptime.RETRY_AFTER_FAILURE_SECONDS - 1
    assert await uptime.get_uptime() == RESULT
    assert len(calls) == 2  # no UptimeRobot call while backing off

    clock[0] += 1
    await uptime.get_uptime()
    assert len(calls) == 3


@pytest.mark.anyio
async def test_failure_without_history_is_unavailable_and_backs_off(clock, monkeypatch):
    calls = fetch_returning(monkeypatch, KeyError("UPTIMEROBOT_MONITOR_KEY"))

    with pytest.raises(uptime.UptimeUnavailable):
        await uptime.get_uptime()
    with pytest.raises(uptime.UptimeUnavailable):
        await uptime.get_uptime()

    assert len(calls) == 1


@pytest.mark.anyio
async def test_history_older_than_the_stale_limit_is_not_shown(clock, monkeypatch):
    fetch_returning(monkeypatch, RESULT, ValueError("bad JSON"))
    await uptime.get_uptime()

    clock[0] += uptime.MAX_STALE_SECONDS
    with pytest.raises(uptime.UptimeUnavailable):
        await uptime.get_uptime()


@pytest.mark.anyio
async def test_requests_do_not_wait_for_a_refresh_in_flight(clock, monkeypatch):
    started, release = threading.Event(), threading.Event()
    calls = []

    def slow_fetch():
        calls.append(1)
        started.set()
        assert release.wait(timeout=5)
        return RESULT

    monkeypatch.setattr(uptime, "fetch_uptime", slow_fetch)
    results = []

    async def first_request():
        results.append(await uptime.get_uptime())

    async with anyio.create_task_group() as group:
        group.start_soon(first_request)
        with anyio.fail_after(5):
            while not started.is_set():
                await anyio.sleep(0.01)

        with pytest.raises(uptime.UptimeUnavailable):  # nothing cached yet, and no waiting
            await uptime.get_uptime()
        assert len(calls) == 1
        release.set()

    assert results == [RESULT]
    assert await uptime.get_uptime() == RESULT
