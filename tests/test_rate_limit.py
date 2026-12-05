from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.config import RATE_LIMIT_WINDOW_SECONDS, RATE_LIMITS
from src.api.middleware import rate_limit
from src.api.middleware.rate_limit import RateLimitMiddleware


@pytest.fixture
def app():
    app = FastAPI()
    app.add_middleware(RateLimitMiddleware)

    @app.post("/predict")
    def predict():
        return {"status": "ok"}

    @app.post("/gradcam")
    def gradcam():
        return {"status": "ok"}

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


def test_limits_are_per_client(app):
    with (
        TestClient(app, client=("203.0.113.1", 50000)) as first,
        TestClient(app, client=("203.0.113.2", 50000)) as second,
    ):
        for _ in range(RATE_LIMITS["/predict"]):
            assert first.post("/predict").status_code == 200

        assert first.post("/predict").status_code == 429
        assert second.post("/predict").status_code == 200


@pytest.mark.parametrize("path", ["/predict", "/gradcam"])
def test_rate_limit(client, path):
    for _ in range(RATE_LIMITS[path]):
        response = client.post(path)
        assert response.status_code == 200

    response = client.post(path)

    assert response.status_code == 429
    assert response.json() == {"detail": "Too many requests. Please try again later."}
    assert 1 <= int(response.headers["Retry-After"]) <= (RATE_LIMIT_WINDOW_SECONDS)


def test_independent_rate_limits(client):
    for _ in range(RATE_LIMITS["/predict"]):
        assert client.post("/predict").status_code == 200

    assert client.post("/predict").status_code == 429

    for _ in range(RATE_LIMITS["/gradcam"]):
        assert client.post("/gradcam").status_code == 200

    assert client.post("/gradcam").status_code == 429


def test_rate_limit_window_expiration(client, monkeypatch):
    current_time = [1000.0]

    monkeypatch.setattr(
        rate_limit,
        "time",
        SimpleNamespace(monotonic=lambda: current_time[0]),
    )

    for _ in range(RATE_LIMITS["/predict"]):
        assert client.post("/predict").status_code == 200

    response = client.post("/predict")
    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) == (RATE_LIMIT_WINDOW_SECONDS)

    current_time[0] += RATE_LIMIT_WINDOW_SECONDS - 1

    response = client.post("/predict")
    assert response.status_code == 429
    assert int(response.headers["Retry-After"]) == 1

    current_time[0] += 1

    assert client.post("/predict").status_code == 200


def test_health_endpoint_not_rate_limited(client):
    for _ in range(RATE_LIMITS["/predict"]):
        assert client.post("/predict").status_code == 200

    assert client.post("/predict").status_code == 429

    for _ in range(RATE_LIMITS["/gradcam"]):
        assert client.post("/gradcam").status_code == 200

    assert client.post("/gradcam").status_code == 429

    for _ in range(30):
        assert client.get("/health").status_code == 200


def test_concurrent_requests_respect_rate_limit(client):
    limit = RATE_LIMITS["/predict"]
    total_requests = limit * 2

    def send_request(_):
        return client.post("/predict").status_code

    with ThreadPoolExecutor(max_workers=10) as executor:
        statuses = list(executor.map(send_request, range(total_requests)))

    assert statuses.count(200) == limit
    assert statuses.count(429) == total_requests - limit


def exhaust(post):
    for _ in range(RATE_LIMITS["/predict"]):
        assert post().status_code == 200
    assert post().status_code == 429


def dashboard_post(client, viewer, key="secret", **extra_headers):
    headers = {"X-VisionX-Key": key, "X-VisionX-Client": viewer, **extra_headers}
    return client.post("/predict", headers=headers)


def test_dashboard_viewers_have_separate_limits(client, monkeypatch):
    monkeypatch.setenv("DASHBOARD_API_KEY", "secret")

    exhaust(lambda: dashboard_post(client, "198.51.100.1"))

    assert dashboard_post(client, "198.51.100.2").status_code == 200


def test_a_new_dashboard_session_does_not_reset_the_limit(client, monkeypatch):
    monkeypatch.setenv("DASHBOARD_API_KEY", "secret")

    exhaust(lambda: dashboard_post(client, "198.51.100.1", **{"X-VisionX-Session": "a"}))

    # Reloading the dashboard used to start a new session with a fresh quota.
    response = dashboard_post(client, "198.51.100.1", **{"X-VisionX-Session": "b"})
    assert response.status_code == 429


def test_forwarded_viewer_ip_needs_the_dashboard_key(client, monkeypatch):
    monkeypatch.setenv("DASHBOARD_API_KEY", "secret")

    exhaust(lambda: dashboard_post(client, "198.51.100.1", key="wrong"))

    # Without the key the header is ignored and the connection's own IP is limited.
    assert dashboard_post(client, "198.51.100.2", key="wrong").status_code == 429
    assert dashboard_post(client, "198.51.100.2").status_code == 200


def test_dashboard_requests_without_a_viewer_ip_share_one_limit(client, monkeypatch):
    monkeypatch.setenv("DASHBOARD_API_KEY", "secret")

    exhaust(lambda: dashboard_post(client, ""))

    assert dashboard_post(client, "not an address").status_code == 429


def test_ipv6_clients_share_a_limit_per_64(app):
    with (
        TestClient(app, client=("2001:db8::1", 50000)) as first,
        TestClient(app, client=("2001:db8::ffff:2", 50000)) as same_64,
        TestClient(app, client=("2001:db8:0:1::1", 50000)) as other_64,
    ):
        exhaust(lambda: first.post("/predict"))

        assert same_64.post("/predict").status_code == 429
        assert other_64.post("/predict").status_code == 200


@pytest.mark.parametrize(
    ("address", "key"),
    [
        ("203.0.113.7", "203.0.113.7"),
        (" 203.0.113.7 ", "203.0.113.7"),
        ("2001:db8:1:2:3:4:5:6", "2001:db8:1:2::/64"),
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("", "unknown"),
        ("testclient", "unknown"),
        ("203.0.113.7, 198.51.100.1", "unknown"),
    ],
)
def test_network_key(address, key):
    assert rate_limit.network_key(address) == key
