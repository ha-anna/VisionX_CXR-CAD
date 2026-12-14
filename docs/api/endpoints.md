# API reference
[English](endpoints.md) | [한국어](endpoints.ko.md)
Set `API_URL` as described in [configuration](configuration.md). See the live OpenAPI schema for machine-readable contracts.

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | HTML landing page (excluded from schema) |
| GET | `/health` | Model readiness (warm-up prediction at startup) |
| POST | `/predict` | Multi-label prediction |
| POST | `/gradcam` | Selected finding explanation |
| GET | `/uptime` | Availability history |

## Health

```bash
curl "${API_URL}/health"
```

Expected: `{"status":"ok","model_loaded":true,"mode":"ensemble","model_version":"<bundle>"}`. At startup the API runs one prediction on a blank image; if that fails, `/health` returns 503 with `model_loaded: false`, so the container health check and deploy fail.

## Prediction

Set `SAMPLE_IMAGE` to a permitted, non-identifiable PNG, JPEG or DICOM file.

```bash
curl -F "file=@${SAMPLE_IMAGE}" "${API_URL}/predict"
```

| Response field | Type / meaning |
|---|---|
| `schema_version` | string, response contract version |
| `model_version` | string, model identifier |
| `scores` | mapping of label to score |
| `detected_diseases` | array of `{name, score}` |
| `top1` | `{name, score, detected}` |
| `heatmap_base64` | Top-1 overlay as Base64 PNG, at most 1024 px on its long side; null when called with `include_heatmap=false` |
| `inference_time_ms` | Time measured inside the prediction handler, including inference and, unless include_heatmap=false, Top-1 Grad-CAM; excludes earlier multipart parsing, response serialization and network transit |
| `thresholds_applied` | boolean |
| `cutoffs` | mapping of label to cutoff, for the operating point in `operating_point` |
| `operating_point` | `youden_j`, `sensitivity_90` or `specificity_90`: the cutoffs behind `cutoffs` and `detected_diseases`; null without cutoffs |
| `operating_points` | the cutoffs of every operating point the model has, by name, so a client can switch without a second request; empty without cutoffs |

The `operating_point` query parameter chooses the cutoffs: `youden_j` (balanced, the default), `sensitivity_90` (high sensitivity, for screening) or `specificity_90` (high specificity, for checking a suspected finding). A name the model does not have gives 422. For example, `curl -F "file=@${SAMPLE_IMAGE}" "${API_URL}/predict?operating_point=specificity_90"`.

A finding is flagged if its score meets its cutoff. Highest score does not imply flagged. Missing thresholds must not be presented as an all-clear. The active bundle defines labels and ordering; the dashboard requires exactly the 14 names in [dashboard settings](../../src/dashboard/settings.py). `LABELS` in [schemas.py](../../src/api/schemas.py) documents the standard set but does not constrain the response dictionary keys.

`/predict` generates a Top-1 Grad-CAM overlay unless called with `include_heatmap=false`. The dashboard uses that option and requests maps through `/gradcam`. Unlike `/predict`, `/gradcam` returns null for an empty activation map.

## Grad-CAM

```bash
curl -F "file=@${SAMPLE_IMAGE}" "${API_URL}/gradcam?disease=Infiltration"
```

The query parameter `disease` must match an active label. Instead of uploading the file again, pass `image_id` from the `/predict` response: the API keeps the last 16 analyzed images in memory for 15 minutes. An unknown or expired ID returns 404, and a request with neither a file nor an ID returns 422; clients then upload the file. The dashboard uses the ID, so each finding sends a few bytes instead of the whole X-ray. Returns `{disease, heatmap_base64, layer_base64}`: `heatmap_base64` is the overlay, scaled down to at most 1024 px on its long side (smaller images keep their size), and `layer_base64` is a transparent RGBA heatmap of at most 512 px that the dashboard places over the image itself. Both are null when the explanation is empty. With `include_overlay=false`, `heatmap_base64` is null and only the layer is returned; the dashboard uses this, because it draws the layer over its own copy of the image. Explanations average Grad-CAM over all DenseNet-121 folds.

## DICOM uploads

`/predict` and `/gradcam` also accept DICOM files (detected by the `DICM` marker or a `.dcm`/`.dicom` name). The API removes patient identifiers and private tags, converts the pixels to an 8-bit PNG and continues as for any PNG; the DICOM header is not kept. Supported: single-frame, uncompressed grayscale images with modality CR, DX, RG, OT or none, within the same size limits as PNG and JPEG (8192 px per side, 16 MP). Compressed files, deflated ones included, are refused from the file header before the image is read. Other files return 400 with a reason (for example CT, multi-frame, colour, compressed, rotated, or marked `BurnedInAnnotation = YES`). The 10 MB upload limit also applies; the dashboard shrinks larger DICOM images before sending them. See [dicom.py](../../src/api/dicom.py).

## Uptime

Returns `status`, `uptime` (percentage or null), and `days` (records with `date` and `uptime`). The window is 30 UTC calendar days including today. Pending or unavailable history is null, not zero. See [uptime.py](../../src/api/uptime.py). Results are cached for 60 seconds. At most one UptimeRobot request runs at a time and none for 30 seconds after a failure; meanwhile other requests get the last result if it is under 10 minutes old, otherwise 503.

## Errors

| Status | Meaning |
|---|---|
| 400 | Invalid image, decoding failure or unsupported DICOM (same on /predict and /gradcam) |
| 413 | Request, file or image exceeds limit |
| 415 | Unsupported format |
| 422 | Missing parameters or unknown finding |
| 429 | Rate limit exceeded |
| 503 | Busy, model unavailable/processing failure, or monitoring failure |

Application errors generally have a `detail` field; proxy errors may have no body. Rate and busy responses include `Retry-After`. The dashboard retains the uploaded image after a prediction failure but clears prediction results. A Grad-CAM failure retains prediction scores and clears the overlay. An invalid replacement upload preserves the current study. See [security](security.md) for limits and [schemas](../../src/api/schemas.py) for exact types.
