from fastapi.testclient import TestClient

import src.api.main as api_main


def test_health_is_503_when_warm_up_fails(bundle_dir, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("broken bundle")

    monkeypatch.setenv("MODEL_BUNDLE_DIR", str(bundle_dir))
    monkeypatch.setattr(api_main, "analyze_ensemble", broken)

    with TestClient(api_main.app) as client:
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["model_loaded"] is False


def test_inference_is_503_when_warm_up_fails(bundle_dir, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("broken bundle")

    monkeypatch.setenv("MODEL_BUNDLE_DIR", str(bundle_dir))
    monkeypatch.setattr(api_main, "analyze_ensemble", broken)
    files = {"file": ("x.png", b"not read", "image/png")}

    with TestClient(api_main.app) as client:
        labels = client.app.state.ensemble[0]["class_names"]
        predict = client.post("/predict", files=files)
        gradcam = client.post("/gradcam", params={"disease": labels[0]}, files=files)

    assert predict.status_code == 503
    assert gradcam.status_code == 503
