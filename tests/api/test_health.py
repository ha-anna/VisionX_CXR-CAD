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
