# Model management

![Inference pipeline](assets/inference.svg)

## Artifact lifecycle

The [Dockerfile](../../Dockerfile) downloads a Hugging Face archive using a required BuildKit token secret, checks SHA-256, extracts under `/workspace/models`, verifies `inference_config.json`, and removes the archive. Use an immutable repository revision. Artifacts are embedded in the image; startup does not download them.

The ensemble bundle contains `inference_config.json` and a `models/` directory. The configuration defines `class_names`, `archs`, `model_files`, `preprocessing`, `use_tta`, `temperatures`, and optional `thresholds_calibrated`. Do not assume a fixed checkpoint count or release-specific filename. The current production Dockerfile requires an ensemble bundle.

### Bundle compatibility

- Every entry in `archs` must have at least one checkpoint in `model_files`; prediction indexes the first architecture and averages each architecture’s models.
- Supported architectures are `densenet121` and `efficientnet_b0`. The checkpoint stem is split from the right into three underscore-separated parts; its first part must match a configured architecture. For example, `densenet121_fold_0.pth` follows that naming structure.
- Include at least one `densenet121` checkpoint. Both `/predict` and `/gradcam` use its first model for Grad-CAM.
- `class_names` must match the dashboard’s 14 names in [settings.py](../../src/dashboard/settings.py). Checkpoint output order and exported calibration settings must agree with that list.
- Provide a usable temperature for every class and compatible preprocessing settings. Some configuration is first consumed during inference; successful startup and `/health` do not establish that the bundle can complete a prediction.

The loader does not explicitly validate every requirement above. Verify a complete prediction and finding-specific Grad-CAM before accepting a new bundle.

## Inference

The loader constructs models, loads weights with `weights_only=True`, validates state dictionaries and sets evaluation mode. Preprocessing uses grayscale decoding, configured CLAHE/resize ordering, three-channel conversion and normalization. Optional horizontal-flip TTA averages sigmoid scores per model; scores are averaged within architectures and then across architectures. Per-label calibration converts clamped scores to logits, divides by temperature and applies sigmoid. Youden J cutoffs are applied to calibrated scores when available.

Grad-CAM uses the first DenseNet-121 model, not the ensemble as a whole. It captures activations and gradients, normalizes and resizes the map, blends it with the image and encodes a PNG overlay. The prediction path always computes a Top-1 overlay. The dashboard discards that returned image and uses separate finding-specific requests, so an analysis with automatic map loading can compute Grad-CAM twice. Calibration and explanations do not establish clinical validity.

## Updating artifacts

Export matching checkpoints and configuration, package the bundle, calculate `sha256sum` of the archive, upload it, record the immutable revision and update the production artifact settings together. Trigger the deployment workflow and verify startup, prediction, thresholds and Grad-CAM. Record both application commit and model revision. Preserve the previous artifact settings for recovery.

The non-root runtime group must have read and directory traversal access to the extracted bundle; the Dockerfile establishes these permissions.

Source: [inference implementation](../../src/models/inference.py). The actual exported bundle was not supplied for this documentation review.
