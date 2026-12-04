from threading import Event, Thread

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.middleware.inference_guard import (
    InferenceGuardMiddleware,
)


def test_shared_inference_capacity():
    app = FastAPI()
    app.add_middleware(InferenceGuardMiddleware)

    started = Event()
    release = Event()
    responses = []

    @app.post("/predict")
    def predict():
        started.set()

        if not release.wait(timeout=10):
            raise RuntimeError("Test timed out.")

        return {"status": "ok"}

    @app.post("/gradcam")
    def gradcam():
        return {"status": "ok"}

    @app.get("/health")
    def health():
        return {"status": "ok"}

    with TestClient(app) as client:
        worker = Thread(target=lambda: responses.append(client.post("/predict")))
        worker.start()

        try:
            assert started.wait(timeout=5)

            # Another prediction must be rejected.
            assert client.post("/predict").status_code == 503

            # Grad-CAM shares the same capacity.
            response = client.post("/gradcam")
            assert response.status_code == 503
            assert "Retry-After" in response.headers

            # Health checks remain available.
            assert client.get("/health").status_code == 200

        finally:
            release.set()
            worker.join(timeout=10)

        assert not worker.is_alive()
        assert responses[0].status_code == 200

        # Capacity becomes available again.
        assert client.post("/gradcam").status_code == 200
