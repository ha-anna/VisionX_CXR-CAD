import json
import logging
import os
from datetime import datetime, timedelta, timezone
from time import monotonic
from urllib.parse import urlencode
from urllib.request import urlopen

import anyio

logger = logging.getLogger(__name__)

DAYS = 30
MONITORS_URL = "https://api.uptimerobot.com/v2/getMonitors"
STATUS_NAMES = {0: "paused", 1: "pending", 2: "up", 8: "warning", 9: "down"}

CACHE_SECONDS = 60  # a successful result is reused this long
RETRY_AFTER_FAILURE_SECONDS = 30  # no UptimeRobot call this long after a failed one
MAX_STALE_SECONDS = 600  # while refreshing fails, an older result is still shown this long

_cache: tuple[float, dict] | None = None  # (monotonic time fetched, result)
_failed_at: float | None = None
_refreshing = False


class UptimeUnavailable(Exception):
    """No uptime history recent enough to show."""


def fetch_uptime():
    now = datetime.now(timezone.utc)
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    first_day = today - timedelta(days=DAYS - 1)
    days = [first_day + timedelta(days=i) for i in range(DAYS)]

    windows = [(day, min(day + timedelta(days=1), now)) for day in days]
    windows.append((first_day, now))
    ranges = "-".join(f"{int(start.timestamp())}_{int(end.timestamp())}" for start, end in windows)

    body = urlencode(
        {
            "api_key": os.environ["UPTIMEROBOT_MONITOR_KEY"],
            "format": "json",
            "custom_uptime_ranges": ranges,
        }
    ).encode("ascii")

    with urlopen(MONITORS_URL, data=body, timeout=8) as response:
        payload = json.load(response)

    monitors = payload.get("monitors", [])
    if payload.get("stat") != "ok" or len(monitors) != 1:
        raise ValueError("Expected one UptimeRobot monitor.")

    monitor = monitors[0]
    status = STATUS_NAMES.get(monitor["status"], "unknown")
    created_at = int(monitor.get("create_datetime") or 0)
    raw_ratios = str(monitor.get("custom_uptime_ranges", "")).split("-")
    ratios = []

    if len(raw_ratios) == len(windows):
        for raw, (_, end) in zip(raw_ratios, windows):
            try:
                ratio = float(raw)
            except ValueError:
                ratio = None

            if (
                ratio is None
                or not 0 <= ratio <= 100
                or not created_at
                or end.timestamp() <= created_at
            ):
                ratio = None

            ratios.append(ratio)
    else:
        ratios = [None] * len(windows)

    return {
        "status": status,
        "uptime": ratios[-1] if status != "pending" else None,
        "days": [
            {"date": day.date().isoformat(), "uptime": ratio if status != "pending" else None}
            for day, ratio in zip(days, ratios)
        ],
    }


def cached(max_age: float) -> dict | None:
    if _cache is not None and monotonic() - _cache[0] < max_age:
        return _cache[1]
    return None


def stale_or_unavailable() -> dict:
    stale = cached(MAX_STALE_SECONDS)
    if stale is None:
        raise UptimeUnavailable("Uptime history is temporarily unavailable.")
    return stale


async def get_uptime() -> dict:
    """Return uptime history without letting a slow UptimeRobot hold up the API.

    At most one UptimeRobot call is in flight, in a worker thread, and none for
    RETRY_AFTER_FAILURE_SECONDS after a failure. Other requests never wait for it: they get
    the last result while it is at most MAX_STALE_SECONDS old, otherwise UptimeUnavailable.
    The flag needs no lock: it is only read and set on the event loop, with no await between.
    """
    global _cache, _failed_at, _refreshing

    fresh = cached(CACHE_SECONDS)
    if fresh is not None:
        return fresh

    backing_off = _failed_at is not None and monotonic() - _failed_at < RETRY_AFTER_FAILURE_SECONDS
    if _refreshing or backing_off:
        return stale_or_unavailable()

    _refreshing = True
    try:
        result = await anyio.to_thread.run_sync(fetch_uptime)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        _failed_at = monotonic()
        logger.warning("UptimeRobot refresh failed: %s", type(exc).__name__)
        stale = cached(MAX_STALE_SECONDS)
        if stale is None:
            raise UptimeUnavailable("Uptime history is temporarily unavailable.") from exc
        return stale
    finally:
        _refreshing = False

    _cache, _failed_at = (monotonic(), result), None
    return result
