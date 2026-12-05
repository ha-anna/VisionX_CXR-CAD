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

from src.api.config import MAX_CONCURRENT_INFERENCES
from src.api.inference_slot import inference_slot
from src.api.middleware.rate_limit import RateLimitMiddleware
from src.api.schemas import (
    LABELS,
    Detection,
    HealthResponse,
    PredictResponse,
    Top1,
)
from src.api.uploads import read_upload
from src.api.uptime import get_uptime
from src.models.inference import (
    VisionXPredictor,
    analyze_ensemble,
    decode_grayscale,
    ensemble_grad_cam,
    load_ensemble_models,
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
    data = buffer.getvalue()

    if app.state.ensemble is not None:
        config, models_by_arch = app.state.ensemble
        analyze_ensemble(
            data, config, models_by_arch, app.state.ensemble_lock, include_heatmap=False
        )
    else:
        app.state.predictor.predict(decode_grayscale(data))


@asynccontextmanager
async def lifespan(app: FastAPI):
    configured_path = os.getenv("MODEL_BUNDLE_DIR", "models/test")
    bundle_dir = Path(configured_path).expanduser()

    if not bundle_dir.is_absolute():
        bundle_dir = PROJECT_ROOT / bundle_dir

    bundle_dir = bundle_dir.resolve()

    logger.info("Loading model bundle: %s", bundle_dir)

    app.state.youden_thresholds = {}

    if (bundle_dir / "inference_config.json").is_file():
        app.state.predictor = None
        app.state.ensemble = load_ensemble_models(bundle_dir, device="cpu")
        config, _ = app.state.ensemble
        bundle_labels = config["class_names"]
        calibrated_thresholds = config.get("thresholds_calibrated")
        if calibrated_thresholds is not None:
            if set(calibrated_thresholds) != set(config["class_names"]):
                raise ValueError("Calibrated thresholds must cover every ensemble label.")

            cutoffs = {label: points["Youden J"] for label, points in calibrated_thresholds.items()}
            if any(
                type(cutoff) not in (int, float) or not 0 <= cutoff <= 1
                for cutoff in cutoffs.values()
            ):
                raise ValueError("Youden thresholds must be numeric values between 0 and 1.")

            app.state.youden_thresholds = cutoffs
    else:
        for filename in ("model.pth", "config.json"):
            if not (bundle_dir / filename).is_file():
                raise FileNotFoundError(f"Missing {filename} in model bundle: {bundle_dir}")

        app.state.predictor = VisionXPredictor(bundle_dir, device="cpu")
        app.state.ensemble = None
        bundle_labels = app.state.predictor.labels

    if set(bundle_labels) != set(LABELS):
        raise ValueError(
            "Model bundle labels must match DISEASES in src/data/labels.py; "
            "the dashboard expects exactly these 14."
        )

    app.state.model_version = bundle_dir.name
    app.state.ensemble_lock = Lock()
    app.state.inference_limiter = CapacityLimiter(MAX_CONCURRENT_INFERENCES)

    app.state.model_ready = False
    started = time.perf_counter()
    try:
        await run_in_threadpool(warm_up, app)
    except Exception:
        logger.exception("Model warm-up failed; /health will report 503")
    else:
        app.state.model_ready = True
        logger.info("Model warm-up took %.0f ms", (time.perf_counter() - started) * 1000)

    try:
        yield
    finally:
        del app.state.predictor
        del app.state.ensemble
        del app.state.model_version
        del app.state.ensemble_lock
        del app.state.inference_limiter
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
        mode="ensemble" if getattr(app.state, "ensemble", None) is not None else "single",
        model_version=getattr(app.state, "model_version", None),
    )


@app.post("/predict", response_model=PredictResponse)
async def predict(request: Request, file: UploadFile = File(...), include_heatmap: bool = True):
    start = time.perf_counter()

    predictor = getattr(app.state, "predictor", None)
    ensemble = getattr(app.state, "ensemble", None)
    if predictor is None and ensemble is None:
        raise HTTPException(
            status_code=503,
            detail="The model is currently unavailable.",
        )

    data, _ = await read_upload(file)  # validation happens before taking the slot
    if ensemble is not None:
        config, models_by_arch = ensemble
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
            raise HTTPException(
                status_code=400, detail="File could not be decoded for inference."
            ) from exc
        except (RuntimeError, OSError) as exc:
            raise HTTPException(
                status_code=503, detail="The model could not process the image."
            ) from exc

        cutoffs = app.state.youden_thresholds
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
        )

    if predictor is None:
        raise HTTPException(
            status_code=503,
            detail="The model is currently unavailable.",
        )

    try:
        async with inference_slot(request):
            result = await run_in_threadpool(lambda: predictor.analyze(decode_grayscale(data)))
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="File could not be decoded for inference."
        ) from exc
    except (RuntimeError, OSError) as exc:
        raise HTTPException(
            status_code=503, detail="The model could not process the image."
        ) from exc

    scores = result["scores"]
    top_label = result["top_label"]

    return PredictResponse(
        model_version=result["model_version"],
        scores=scores,
        detected_diseases=[],
        top1=Top1(
            name=top_label,
            score=scores[top_label],
            detected=False,
        ),
        heatmap_base64=result["gradcam_overlay_png_base64"],
        inference_time_ms=(time.perf_counter() - start) * 1000,
    )


@app.post("/gradcam")
async def gradcam(request: Request, disease: str, file: UploadFile = File(...)):
    predictor = getattr(app.state, "predictor", None)
    ensemble = getattr(app.state, "ensemble", None)

    if ensemble is not None:
        config, models_by_arch = ensemble
        labels = config["class_names"]
    elif predictor is not None:
        labels = predictor.labels
    else:
        raise HTTPException(status_code=503, detail="The model is currently unavailable.")

    if disease not in labels:
        raise HTTPException(status_code=422, detail="Unknown disease label.")

    data, _ = await read_upload(file)  # validation happens before taking the slot

    try:
        async with inference_slot(request):
            if ensemble is not None:
                explanation = await run_in_threadpool(
                    ensemble_grad_cam,
                    data,
                    config,
                    models_by_arch,
                    app.state.ensemble_lock,
                    disease,
                )
            elif predictor is not None:
                explanation = await run_in_threadpool(
                    lambda: predictor.grad_cam(decode_grayscale(data), disease)
                )
            else:
                raise HTTPException(
                    status_code=503,
                    detail="The model is currently unavailable.",
                )

        logger.debug("Grad-CAM overlay ready for %s", disease)
        if explanation["empty"]:
            return {"disease": disease, "heatmap_base64": None, "layer_base64": None}

        overlay = png_base64(explanation["overlay"])
        layer = png_base64(explanation["layer"])
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="File could not be decoded for inference."
        ) from exc
    except (RuntimeError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Grad-CAM generation failed.") from exc

    return {"disease": disease, "heatmap_base64": overlay, "layer_base64": layer}


@app.get("/uptime")
def uptime():
    try:
        return get_uptime()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Uptime history is temporarily unavailable.",
        ) from exc
