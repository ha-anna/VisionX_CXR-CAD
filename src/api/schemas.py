from typing import Literal

from pydantic import BaseModel, Field

from src.data.labels import DISEASES

LABELS = list(DISEASES)

# Operating points, by the name used in requests and responses, and the criterion each is
# stored under in the model bundle's thresholds_calibrated.
OperatingPoint = Literal["youden_j", "sensitivity_90", "specificity_90"]
OPERATING_POINTS: dict[str, str] = {
    "youden_j": "Youden J",  # balanced; the default
    "sensitivity_90": "Sens 90%",  # high sensitivity: flags about 9 in 10 images with the finding
    "specificity_90": "Spec 90%",  # high specificity: flags about 1 in 10 images without it
}
DEFAULT_OPERATING_POINT: OperatingPoint = "youden_j"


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
    # The operating point behind cutoffs and detected_diseases, and the cutoffs of every
    # operating point the model has, so clients can switch without a second request.
    operating_point: OperatingPoint | None = None
    operating_points: dict[str, dict[str, float]] = Field(default_factory=dict)
    # Pass to /gradcam instead of uploading the image again. Expires after a while or on restart.
    image_id: str | None = None


class HealthResponse(BaseModel):
    status: str
    model_loaded: bool
    mode: str
    model_version: str | None = None
