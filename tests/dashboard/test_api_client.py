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


class Response:
    def __init__(self, body, status_code=200):
        self.body = body
        self.status_code = status_code

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


@pytest.mark.parametrize(
    ("images", "kept"),
    [
        # Older API that always sends the overlay too: only the drawn layer is kept.
        ({"heatmap_base64": "OVERLAY", "layer_base64": "LAYER"}, (None, "LAYER")),
        ({"heatmap_base64": None, "layer_base64": "LAYER"}, (None, "LAYER")),
        # API without layers: the overlay is what gets drawn.
        ({"heatmap_base64": "OVERLAY"}, ("OVERLAY", None)),
        # Empty explanation.
        ({"heatmap_base64": None, "layer_base64": None}, (None, None)),
    ],
)
def test_gradcam_request_keeps_only_the_image_it_draws(monkeypatch, images, kept):
    sent = {}

    def post(url, **kwargs):
        sent.update(kwargs)
        return Response({"disease": "Mass", **images})

    monkeypatch.setattr(api_client.SESSION, "post", post)
    monkeypatch.setattr(api_client, "DASHBOARD_API_KEY", "")

    result = api_client.gradcam_request(b"png", "x.png", "image/png", "Mass")

    assert (result["heatmap"], result["layer"]) == kept
    assert sent["params"] == {"disease": "Mass", "include_overlay": "false"}


@pytest.mark.parametrize(
    "images", [{"heatmap_base64": ""}, {"heatmap_base64": None, "layer_base64": 7}]
)
def test_gradcam_request_rejects_invalid_images(monkeypatch, images):
    monkeypatch.setattr(
        api_client.SESSION, "post", lambda url, **kwargs: Response({"disease": "Mass", **images})
    )
    monkeypatch.setattr(api_client, "DASHBOARD_API_KEY", "")

    with pytest.raises(ValueError):
        api_client.gradcam_request(b"png", "x.png", "image/png", "Mass")


def test_uploads_get_more_than_a_few_seconds(monkeypatch):
    # requests applies the first timeout value to sending the upload as well.
    sent = []

    def post(url, **kwargs):
        sent.append(kwargs["timeout"])
        return Response({"disease": "Mass", "heatmap_base64": None, "layer_base64": None})

    monkeypatch.setattr(api_client.SESSION, "post", post)
    monkeypatch.setattr(api_client, "DASHBOARD_API_KEY", "")

    api_client.gradcam_request(b"png", "x.png", "image/png", "Mass")

    assert sent == [api_client.REQUEST_TIMEOUT]
    upload, response = api_client.REQUEST_TIMEOUT
    assert upload >= 30 and response >= 60


LAYER_ONLY = {"disease": "Mass", "heatmap_base64": None, "layer_base64": "LAYER"}


def record_posts(monkeypatch, *responses):
    """Answer each SESSION.post with the next response; return what was sent."""
    sent = []

    def post(url, **kwargs):
        sent.append(kwargs)
        return responses[len(sent) - 1]

    monkeypatch.setattr(api_client.SESSION, "post", post)
    monkeypatch.setattr(api_client, "DASHBOARD_API_KEY", "")
    return sent


def test_gradcam_by_image_id_sends_no_file(monkeypatch):
    sent = record_posts(monkeypatch, Response(LAYER_ONLY))

    result = api_client.gradcam_request(b"png", "x.png", "image/png", "Mass", image_id="abc")

    assert result["layer"] == "LAYER"
    assert len(sent) == 1
    assert sent[0]["params"]["image_id"] == "abc"
    assert "files" not in sent[0]


@pytest.mark.parametrize("status", [404, 422])  # expired ID; API without image IDs
def test_gradcam_uploads_the_file_when_the_id_is_not_accepted(monkeypatch, status):
    sent = record_posts(monkeypatch, Response({"detail": "no"}, status), Response(LAYER_ONLY))

    result = api_client.gradcam_request(b"png", "x.png", "image/png", "Mass", image_id="old")

    assert result["layer"] == "LAYER"
    assert len(sent) == 2
    assert sent[1]["files"]["file"][1] == b"png"
    assert "image_id" not in sent[1]["params"]


def test_gradcam_without_an_id_uploads_the_file(monkeypatch):
    sent = record_posts(monkeypatch, Response(LAYER_ONLY))

    api_client.gradcam_request(b"png", "x.png", "image/png", "Mass")

    assert len(sent) == 1
    assert "files" in sent[0]

