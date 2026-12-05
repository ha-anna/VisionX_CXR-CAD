from types import SimpleNamespace

import pytest
from services import api_client
from services.api_client import viewer_ip


@pytest.mark.parametrize(
    ("forwarded_for", "peer", "hops", "expected"),
    [
        # Render appends the address it received the request from.
        (["203.0.113.7"], "10.0.0.5", 1, "203.0.113.7"),
        # Entries the browser wrote itself sit further left and are skipped.
        (["1.2.3.4, 203.0.113.7"], "10.0.0.5", 1, "203.0.113.7"),
        (["1.2.3.4", "203.0.113.7"], "10.0.0.5", 1, "203.0.113.7"),
        # Two proxies: the viewer is second from the right.
        (["1.2.3.4, 203.0.113.7, 198.51.100.9"], "10.0.0.5", 2, "203.0.113.7"),
        # Not behind the expected proxies (local development): the connection's address.
        ([], "172.18.0.1", 1, "172.18.0.1"),
        (["203.0.113.7"], "172.18.0.1", 0, "172.18.0.1"),
        ([], None, 1, ""),
    ],
)
def test_viewer_ip(forwarded_for, peer, hops, expected):
    assert viewer_ip(forwarded_for, peer, hops) == expected


class Headers:
    def __init__(self, values):
        self.values = values

    def get_all(self, name):
        return self.values if name.lower() == "x-forwarded-for" else []


def test_request_headers_send_the_viewer_ip(monkeypatch):
    context = SimpleNamespace(headers=Headers(["1.2.3.4, 203.0.113.7"]), ip_address="10.0.0.5")
    monkeypatch.setattr(api_client, "st", SimpleNamespace(context=context))
    monkeypatch.setattr(api_client, "DASHBOARD_API_KEY", "secret")
    monkeypatch.setattr(api_client, "DASHBOARD_PROXY_HOPS", 1)

    assert api_client.request_headers() == {
        "X-VisionX-Key": "secret",
        "X-VisionX-Client": "203.0.113.7",
    }


def test_no_headers_without_the_key(monkeypatch):
    monkeypatch.setattr(api_client, "DASHBOARD_API_KEY", "")

    assert api_client.request_headers() == {}
