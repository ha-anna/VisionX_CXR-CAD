# Model management
[English](model-management.md) | [한국어](model-management.ko.md)
![Inference pipeline](assets/inference.svg)

## Artifact lifecycle

The [Dockerfile](../../Dockerfile) downloads the archive from the public Hugging Face repository (an optional BuildKit secret `hf_token` adds a token, for a private copy), checks SHA-256, extracts under `/workspace/models`, verifies `inference_config.json`, and removes the archive. Use an immutable repository revision. Artifacts are embedded in the image; startup does not download them.

The ensemble bundle contains `inference_config.json` and a `models/` directory. The configuration defines `class_names`, `archs`, `model_files`, `preprocessing`, `use_tta`, `temperatures`, and optional `thresholds_calibrated`. Do not assume a fixed checkpoint count or release-specific filename. The API accepts no other bundle format.

### Bundle compatibility

- Every entry in `archs` must have at least one checkpoint in `model_files`; prediction indexes the first architecture and averages each architecture’s models.
- Supported architectures are `densenet121` and `efficientnet_b0`. The checkpoint stem is split from the right into three underscore-separated parts; its first part must match a configured architecture. For example, `densenet121_fold_0.pth` follows that naming structure.
- Include at least one `densenet121` checkpoint. `/predict` and `/gradcam` average Grad-CAM over all of them.
- `class_names` must match the dashboard’s 14 names in [settings.py](../../src/dashboard/settings.py). Checkpoint output order and exported calibration settings must agree with that list.
- Provide a usable temperature for every class and compatible preprocessing settings. Some configuration is first consumed during inference; startup runs one warm-up prediction, and /health reports 503 if it fails.

The loader does not explicitly validate every requirement above. Verify a complete prediction and finding-specific Grad-CAM before accepting a new bundle.

## Inference

The loader constructs models, loads weights with `weights_only=True`, validates state dictionaries and sets evaluation mode. Preprocessing uses grayscale decoding (OpenCV, one decoder for all paths; Pillow only validates uploads), configured CLAHE/resize ordering, three-channel conversion and normalization. Optional horizontal-flip TTA averages sigmoid scores per model; scores are averaged within architectures and then across architectures. Per-label calibration converts clamped scores to logits, divides by temperature and applies sigmoid. Youden J cutoffs are applied to calibrated scores when available.

Grad-CAM averages the maps of all DenseNet-121 folds, each scaled to 0–1. EfficientNet members and the flipped TTA view are not included (the flip is supported but off, to keep each map near 1 s on CPU). It captures activations and gradients, normalizes and resizes the map, blends it with the image at display size (at most 1024 px) and encodes a PNG overlay. The prediction path computes a Top-1 overlay unless include_heatmap=false; the dashboard skips it and requests finding-specific maps. Calibration and explanations do not establish clinical validity.

## Updating artifacts

Export matching checkpoints and configuration, package the bundle, calculate `sha256sum` of the archive, upload it, record the immutable revision and update the production artifact settings together. With the new bundle in `models/` and `MODEL_BUNDLE_DIR` pointing to it, run `make record-model-scores` and commit the file it writes, `configs/expected_scores/<bundle name>.json`: deployment checks the new image's scores for the sample X-ray against it (within 0.001) and stops if it is missing or any score differs. Run `make check-model-scores` after changing preprocessing, calibration or library versions; a deliberate change needs the scores recorded again. Trigger the deployment workflow and verify startup, prediction, thresholds and Grad-CAM. Record both application commit and model revision. Preserve the previous artifact settings for recovery.

The non-root runtime group must have read and directory traversal access to the extracted bundle; the Dockerfile establishes these permissions.

Source: [inference implementation](../../src/models/inference.py). The actual exported bundle was not supplied for this documentation review.
