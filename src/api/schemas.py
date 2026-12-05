from pydantic import BaseModel, Field

from src.data.labels import DISEASES

LABELS = list(DISEASES)


class Detection(BaseModel):
    name: str
    score: float = Field(ge=0, le=1)


class Top1(Detection):
    detected: bool


class PredictResponse(BaseModel):
    schema_version: str = "0.1"
    model_version: str
    is_stub: bool
    scores: dict[str, float]
    detected_diseases: list[Detection]
    top1: Top1
    heatmap_base64: str | None
    inference_time_ms: float
    thresholds_applied: bool = False
    cutoffs: dict[str, float] = Field(default_factory=dict)


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    mode: str
    model_version: str | None = None
