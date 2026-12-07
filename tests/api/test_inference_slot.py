import io
from threading import Event, Thread

from PIL import Image

import src.api.main as api_main
from src.api import inference_slot


def png():
    buffer = io.BytesIO()
    Image.new("L", (64, 64)).save(buffer, format="PNG")
    return buffer.getvalue()


def post_predict(client, data):
    return client.post("/predict", files={"file": ("x.png", data, "image/png")})


def test_busy_slot_waits_then_rejects_but_uploads_are_checked_first(client, monkeypatch):
    labels = client.app.state.ensemble[0]["class_names"]
    started, release = Event(), Event()

    def blocking_analyze(*args, **kwargs):
        started.set()
        assert release.wait(timeout=10)
        return dict.fromkeys(labels, 0.1), labels[0], None

    monkeypatch.setattr(api_main, "analyze_ensemble", blocking_analyze)
    monkeypatch.setattr(inference_slot, "INFERENCE_QUEUE_TIMEOUT_SECONDS", 0.2)

    responses = []
    worker = Thread(target=lambda: responses.append(post_predict(client, png())))
    worker.start()

    try:
        assert started.wait(timeout=5)

        busy = post_predict(client, png())
        assert busy.status_code == 503
        assert "Retry-After" in busy.headers

        # The upload is validated before waiting for the slot, so a bad file is 400, not 503.
        assert post_predict(client, b"not an image").status_code == 400

        assert client.get("/health").status_code == 200
    finally:
        release.set()
        worker.join(timeout=10)

    assert responses[0].status_code == 200
