import base64
import io
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock

from anyio import CapacityLimiter
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from starlette.concurrency import run_in_threadpool

from src.api.config import (
    IMAGE_CACHE_ITEMS,
    IMAGE_CACHE_SECONDS,
    MAX_CONCURRENT_DECODES,
    MAX_CONCURRENT_INFERENCES,
)
from src.api.image_cache import ImageCache
from src.api.inference_slot import inference_slot
from src.api.middleware.rate_limit import RateLimitMiddleware
from src.api.schemas import (
    DEFAULT_OPERATING_POINT,
    LABELS,
    OPERATING_POINTS,
    Detection,
    HealthResponse,
    OperatingPoint,
    PredictResponse,
    Top1,
)
from src.api.uploads import read_upload
from src.api.uptime import UptimeUnavailable, get_uptime
from src.models.inference import (
    analyze_ensemble,
    ensemble_grad_cam,
    load_ensemble_models,
    validate_temperatures,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("visionx.api")


def warm_up(app: FastAPI) -> None:
    """Run one prediction on a blank image so /health reflects a model that can answer."""
    buffer = io.BytesIO()
    Image.new("L", (256, 256)).save(buffer, format="PNG")
    config, models_by_arch = app.state.ensemble
    analyze_ensemble(
        buffer.getvalue(), config, models_by_arch, app.state.ensemble_lock, include_heatmap=False
    )


def load_operating_points(config):
    """Cutoffs per operating point from the bundle's calibrated thresholds; {} without any.

    Youden's J is required for every label. The 90% sensitivity and 90% specificity points are
    offered when the bundle has them for every label.
    """
    thresholds = config.get("thresholds_calibrated")
    if thresholds is None:
        return {}
    if set(thresholds) != set(config["class_names"]):
        raise ValueError("Calibrated thresholds must cover every ensemble label.")

    points = {}
    for point, criterion in OPERATING_POINTS.items():
        if not all(criterion in by_label for by_label in thresholds.values()):
            if point == DEFAULT_OPERATING_POINT:
                raise ValueError("Calibrated thresholds need a Youden J cutoff for every label.")
            continue
        cutoffs = {label: by_label[criterion] for label, by_label in thresholds.items()}
        if any(
            type(cutoff) not in (int, float) or not 0 <= cutoff <= 1 for cutoff in cutoffs.values()
        ):
            raise ValueError(f"{criterion} thresholds must be numeric values between 0 and 1.")
        points[point] = cutoffs
    return points


@asynccontextmanager
async def lifespan(app: FastAPI):
    configured_path = os.getenv("MODEL_BUNDLE_DIR", "models/test")
    bundle_dir = Path(configured_path).expanduser()

    if not bundle_dir.is_absolute():
        bundle_dir = PROJECT_ROOT / bundle_dir

    bundle_dir = bundle_dir.resolve()

    logger.info("Loading model bundle: %s", bundle_dir)

    if not (bundle_dir / "inference_config.json").is_file():
        raise FileNotFoundError(f"Missing inference_config.json in model bundle: {bundle_dir}")

    app.state.ensemble = load_ensemble_models(bundle_dir, device="cpu")
    config, _ = app.state.ensemble

    if set(config["class_names"]) != set(LABELS):
        raise ValueError(
            "Model bundle labels must match DISEASES in src/data/labels.py; "
            "the dashboard expects exactly these 14."
        )
    validate_temperatures(config)

    app.state.operating_points = load_operating_points(config)

    app.state.model_version = bundle_dir.name
    app.state.ensemble_lock = Lock()
    app.state.inference_limiter = CapacityLimiter(MAX_CONCURRENT_INFERENCES)
    app.state.decode_limiter = CapacityLimiter(MAX_CONCURRENT_DECODES)
    app.state.image_cache = ImageCache(IMAGE_CACHE_ITEMS, IMAGE_CACHE_SECONDS)

    app.state.model_ready = False
    started = time.perf_counter()
    try:
        await run_in_threadpool(warm_up, app)
    except Exception:  # report through /health instead of crashing
        logger.exception("Model warm-up failed; /health will report 503")
    else:
        app.state.model_ready = True
        logger.info("Model warm-up took %.0f ms", (time.perf_counter() - started) * 1000)

    try:
        yield
    finally:
        del app.state.ensemble
        del app.state.model_version
        del app.state.ensemble_lock
        del app.state.inference_limiter
        del app.state.decode_limiter
        del app.state.image_cache
        del app.state.model_ready


app = FastAPI(
    title="VisionX CXR-CAD API",
    lifespan=lifespan,
)

app.add_middleware(RateLimitMiddleware)


def png_base64(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def loaded_ensemble():
    """The loaded (config, models_by_arch), or 503 unless the warm-up prediction succeeded.

    Matches /health: a bundle that failed warm-up would otherwise answer 500 on every request.
    """
    ensemble = getattr(app.state, "ensemble", None)
    if ensemble is None or not getattr(app.state, "model_ready", False):
        raise HTTPException(status_code=503, detail="The model is currently unavailable.")
    return ensemble


@app.get("/", response_class=FileResponse, include_in_schema=False)
def root():
    return FileResponse(Path(__file__).with_name("index.html"), media_type="text/html")


@app.get("/health", response_model=HealthResponse, responses={503: {"model": HealthResponse}})
def health(response: Response):
    ready = getattr(app.state, "model_ready", False)
    if not ready:
        response.status_code = 503

    return HealthResponse(
        status="ok" if ready else "unavailable",
        model_loaded=ready,
        mode="ensemble",
        model_version=getattr(app.state, "model_version", None),
    )


@app.post("/predict", response_model=PredictResponse)
async def predict(
    request: Request,
    file: UploadFile = File(...),
    include_heatmap: bool = True,
    operating_point: OperatingPoint = DEFAULT_OPERATING_POINT,
):
    """Scores for the 14 findings, and the findings that reach their cutoff.

    ``operating_point`` chooses the cutoffs: ``youden_j`` (balanced, the default),
    ``sensitivity_90`` (high sensitivity) or ``specificity_90`` (high specificity). The response
    also carries every operating point's cutoffs.
    """
    start = time.perf_counter()
    config, models_by_arch = loaded_ensemble()
    points = app.state.operating_points
    if points and operating_point not in points:
        raise HTTPException(
            status_code=422, detail="This operating point is not available for the model."
        )

    # Validation happens before taking the inference slot.
    data, _ = await read_upload(file, app.state.decode_limiter)
    image_id = app.state.image_cache.add(data)
    try:
        async with inference_slot(request):
            scores, top_label, heatmap_base64 = await run_in_threadpool(
                analyze_ensemble,
                data,
                config,
                models_by_arch,
                app.state.ensemble_lock,
                include_heatmap=include_heatmap,
            )
    except ValueError as exc:
        logger.warning("Upload could not be decoded for prediction: %s", exc)
        raise HTTPException(
            status_code=400, detail="File could not be decoded for inference."
        ) from exc
    except (RuntimeError, OSError) as exc:
        # HTTPException is not logged by Starlette: without this a failing model is invisible.
        logger.exception("Prediction failed")
        raise HTTPException(
            status_code=503, detail="The model could not process the image."
        ) from exc

    cutoffs = points.get(operating_point, {})
    detections = [
        Detection(name=label, score=score)
        for label, score in scores.items()
        if label in cutoffs and score >= cutoffs[label]
    ]

    return PredictResponse(
        model_version=app.state.model_version,
        scores=scores,
        detected_diseases=detections,
        top1=Top1(
            name=top_label,
            score=scores[top_label],
            detected=any(detection.name == top_label for detection in detections),
        ),
        heatmap_base64=heatmap_base64,
        inference_time_ms=(time.perf_counter() - start) * 1000,
        thresholds_applied=bool(cutoffs),
        cutoffs=cutoffs,
        operating_point=operating_point if cutoffs else None,
        operating_points=points,
        image_id=image_id,
    )


@app.post("/gradcam")
async def gradcam(
    request: Request,
    disease: str,
    file: UploadFile | None = File(None),
    image_id: str | None = None,
    include_overlay: bool = True,
):
    """Grad-CAM for one finding, for an uploaded file or an ``image_id`` from /predict.

    An unknown or expired ID returns 404; the client then uploads the file instead.
    ``include_overlay=false`` returns only the transparent layer, for clients that draw it over
    their own copy of the image (the dashboard does).
    """
    config, models_by_arch = loaded_ensemble()

    if disease not in config["class_names"]:
        raise HTTPException(status_code=422, detail="Unknown disease label.")

    if image_id is not None:
        data = app.state.image_cache.get(image_id)
        if data is None:
            raise HTTPException(status_code=404, detail="Unknown or expired image_id.")
    elif file is not None:
        # Validation happens before taking the inference slot.
        data, _ = await read_upload(file, app.state.decode_limiter)
    else:
        raise HTTPException(status_code=422, detail="Send a file or an image_id.")

    try:
        async with inference_slot(request):
            explanation = await run_in_threadpool(
                ensemble_grad_cam,
                data,
                config,
                models_by_arch,
                app.state.ensemble_lock,
                disease,
            )

        logger.debug("Grad-CAM overlay ready for %s", disease)
        if explanation["empty"]:
            return {"disease": disease, "heatmap_base64": None, "layer_base64": None}

        overlay = png_base64(explanation["overlay"]) if include_overlay else None
        layer = png_base64(explanation["layer"])
    except ValueError as exc:
        logger.warning("Upload could not be decoded for Grad-CAM: %s", exc)
        raise HTTPException(
            status_code=400, detail="File could not be decoded for inference."
        ) from exc
    except (RuntimeError, OSError) as exc:
        logger.exception("Grad-CAM failed for %s", disease)
        raise HTTPException(status_code=503, detail="Grad-CAM generation failed.") from exc

    return {"disease": disease, "heatmap_base64": overlay, "layer_base64": layer}


@app.get("/uptime")
async def uptime():
    try:
        return await get_uptime()
    except UptimeUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail="Uptime history is temporarily unavailable.",
        ) from exc
