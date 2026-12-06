from pydantic import BaseModel, Field

from src.data.labels import DISEASES

LABELS = list(DISEASES)


class Detection(BaseModel):
    name: str
    score: float = Field(ge=0, le=1)


class Top1(Detection):
    detected: bool


class PredictResponse(BaseModel):
    schema_version: str = "1.0"
    model_version: str
    scores: dict[str, float]
    detected_diseases: list[Detection]
    top1: Top1
    heatmap_base64: str | None
    inference_time_ms: float
    thresholds_applied: bool = False
    cutoffs: dict[str, float] = Field(default_factory=dict)
    # Pass to /gradcam instead of uploading the image again. Expires after a while or on restart.
    image_id: str | None = None


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    mode: str
    model_version: str | None = None
