---
license: mit
library_name: pytorch
pipeline_tag: image-classification
tags:
  - medical-imaging
  - chest-x-ray
  - radiology
  - multi-label-classification
  - densenet
  - efficientnet
  - grad-cam
  - ensemble
metrics:
  - roc_auc
---

# VisionX ensemble: chest X-ray multi-label classifier

Ten CNNs (5 DenseNet-121 + 5 EfficientNet-B0) trained on NIH ChestX-ray14 to score 14 findings on a frontal chest X-ray. This is the model behind [VisionX_CXR-CAD](https://github.com/ha-anna/VisionX_CXR-CAD), a student capstone project at Sogang University (2026-2 Capstone Design, AI Healthcare track).

> **Educational project, not for diagnosis.** All results are measured against the NIH ChestX-ray14 labels, which were extracted automatically from radiology reports and contain errors. They are not clinical performance figures. Do not use this model to make medical decisions, and do not upload identifiable patient images to the demo.

**Try it:** [VisionX dashboard](https://visionx-viewer.onrender.com/) · [API reference](https://api.visionx.haanna.com/docs) · [Code](https://github.com/ha-anna/VisionX_CXR-CAD)

## Files

`visionx-ensemble-2026-11-23.tar.gz` (208 MB) extracts to:

```
2026_11_23_ensemble/
├── inference_config.json      labels, preprocessing, temperatures, cutoffs
└── models/
    ├── densenet121_g0_f0.pth … densenet121_g0_f4.pth
    └── efficientnet_b0_g0_f0.pth … efficientnet_b0_g0_f4.pth
```

Each `.pth` is a PyTorch `state_dict` for a torchvision model whose classifier is replaced by `Linear(in_features, 14)`. `g0` is the focal-loss γ (0, so class-weighted BCE) and `f0`–`f4` the cross-validation fold.

The deployed release is commit `385700e7b95439a4cc7bea437224104a68fb82a4`, archive SHA-256 `50704ce4336c111abfc8368a1bdb1ef09605518dd637a5b15a1581e01ad4b6cf`. Pin that commit for reproducible results.

## Findings

Atelectasis, Cardiomegaly, Effusion, Infiltration, Mass, Nodule, Pneumonia, Pneumothorax, Consolidation, Edema, Emphysema, Fibrosis, Pleural_Thickening, Hernia. Outputs are independent sigmoid scores (multi-label); "No Finding" is all 14 below their cutoffs.

## Intended use

- **Intended:** teaching and research on multi-label chest X-ray classification, calibration and explainability; a demonstration of a reading-aid interface.
- **Out of scope:** diagnosis, triage or any clinical decision; lateral views; images that are not chest X-rays (the model does not reject them and will still return scores); paediatric images without separate validation.

## Training data

- **Dataset:** [NIH ChestX-ray14](https://nihcc.app.box.com/v/ChestXray-NIHCC), 112,120 frontal images from 30,805 patients. A quality filter removed 5 low-contrast images.
- **Split:** by patient: 85% train, 15% fixed test (16,724 images, 4,621 patients), then 5-fold GroupKFold inside train. No patient appears in two sets.
- **Imbalance:** prevalence ranges from 17.7% (Infiltration) to 0.2% (Hernia). Each finding's loss is weighted by the square root of its negative-to-positive ratio, capped at 50.

## Training procedure

- **Preprocessing:** grayscale, CLAHE (clip limit 2.0, 8 × 8 tiles) on the original image, resize to 224 × 224 (`INTER_AREA`), scale to [0, 1], repeat to 3 channels, ImageNet mean and std.
- **Models:** DenseNet-121 and EfficientNet-B0 from ImageNet weights (torchvision), 14-output head.
- **Optimisation:** class-weighted BCE (focal loss with γ = 1 and 2 was tested and was worse), AdamW with cosine annealing, early stopping on validation AUROC (patience 5). One model per fold and architecture.
- **Ensemble:** sigmoid scores averaged over the 5 folds of each architecture, then over the 2 architectures, each on the image and its horizontal flip.
- **Calibration:** one temperature per finding, fitted on out-of-fold predictions: `p = sigmoid(logit(p_ensemble) / T)`.
- **Cutoffs:** three per finding (Youden's J, 90% sensitivity, 90% specificity), chosen on out-of-fold predictions and stored in `thresholds_calibrated`. They apply to the calibrated score. The VisionX viewer uses Youden's J.

## Evaluation

On the fixed NIH test set, never used for training, tuning or calibration:

| Measure | Result |
| --- | --- |
| Mean AUROC, 14 findings | **0.8478** (single DenseNet-121: 0.8330) |
| Mean AUPRC | 0.277 |
| Mean ECE | 0.0428 after temperature scaling (0.0854 before) |
| Largest subgroup gap in mean AUROC (sex, age, view) | 0.025 (age) |
| External: CheXpert validation, 202 frontal images, 7 shared findings | 0.8536 mean AUROC (0.8589 on NIH for the same findings) |
| CPU inference, 10 models with flip TTA | 353 ms median per image on a VPS |

| Finding | AUROC | AUPRC | Youden's J cutoff |
| --- | --- | --- | --- |
| Hernia | 0.939 | 0.365 | 0.001 |
| Emphysema | 0.935 | 0.398 | 0.033 |
| Cardiomegaly | 0.921 | 0.292 | 0.047 |
| Edema | 0.902 | 0.181 | 0.058 |
| Effusion | 0.890 | 0.536 | 0.315 |
| Pneumothorax | 0.886 | 0.347 | 0.095 |
| Mass | 0.857 | 0.339 | 0.090 |
| Fibrosis | 0.833 | 0.123 | 0.014 |
| Consolidation | 0.829 | 0.174 | 0.063 |
| Pleural_Thickening | 0.823 | 0.151 | 0.042 |
| Atelectasis | 0.814 | 0.350 | 0.166 |
| Pneumonia | 0.771 | 0.047 | 0.009 |
| Nodule | 0.767 | 0.233 | 0.067 |
| Infiltration | 0.703 | 0.337 | 0.353 |

Full results, figures and the analysis behind them: [model evaluation results](https://github.com/ha-anna/VisionX_CXR-CAD/blob/main/docs/model-evaluation-results.md).

## Limitations and biases

- **Label noise:** NIH labels come from text mining of reports. Many of the most confident "errors" look like label errors, so all metrics are approximate.
- **Possible shortcut learning:** on 100 flagged test images, 12 Grad-CAM heatmaps point mostly at the upper abdomen, the image border, a bone or a device, mostly for weak Fibrosis and Hernia flags.
- **Very low cutoffs** for rare findings (Hernia 0.001, Fibrosis 0.014): near-zero scores can be flagged.
- **Domain shift:** trained on one hospital (NIH Clinical Center). The per-finding temperatures did not transfer to CheXpert (ECE 0.119 → 0.132), and per-finding AUROC moved in both directions. Recalibrate before using it on another source.
- **Low PPV for rare findings** at every cutoff, because of low prevalence.
- **Resolution:** 224 × 224 limits small findings; a one-fold experiment at 320 × 320 raised validation AUROC by 0.005, mostly for nodules.

## How to use

Requires `torch`, `torchvision`, `opencv-python`, `numpy` and `huggingface_hub`.

```python
import json
import tarfile
from pathlib import Path

import cv2
import numpy as np
import torch
from huggingface_hub import hf_hub_download
from torchvision.models import densenet121, efficientnet_b0

archive = hf_hub_download(
    "visionx-cxr-cad/visionx-ensemble",
    "visionx-ensemble-2026-11-23.tar.gz",
    revision="385700e7b95439a4cc7bea437224104a68fb82a4",
)
with tarfile.open(archive) as tar:
    tar.extractall("models", filter="data")
bundle = Path("models/2026_11_23_ensemble")
config = json.loads((bundle / "inference_config.json").read_text())
labels = config["class_names"]


def build(arch):
    if arch == "densenet121":
        model = densenet121(weights=None)
        model.classifier = torch.nn.Linear(model.classifier.in_features, len(labels))
    else:
        model = efficientnet_b0(weights=None)
        model.classifier[1] = torch.nn.Linear(model.classifier[1].in_features, len(labels))
    return model


models = {arch: [] for arch in config["archs"]}
for name in config["model_files"]:
    arch = Path(name).stem.rsplit("_", 2)[0]
    model = build(arch)
    model.load_state_dict(torch.load(bundle / "models" / name, map_location="cpu", weights_only=True))
    models[arch].append(model.eval())


def preprocess(path):
    p = config["preprocessing"]
    gray = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    clahe = cv2.createCLAHE(clipLimit=p["clahe"]["clipLimit"], tileGridSize=tuple(p["clahe"]["tileGridSize"]))
    gray = clahe.apply(gray)
    height, width = p["resize"]
    gray = cv2.resize(gray, (width, height), interpolation=cv2.INTER_AREA)
    x = torch.from_numpy(gray).float().div(255).expand(3, -1, -1)
    mean = torch.tensor(p["normalize_mean"]).view(3, 1, 1)
    std = torch.tensor(p["normalize_std"]).view(3, 1, 1)
    return ((x - mean) / std).unsqueeze(0)


@torch.inference_mode()
def predict(path):
    x = preprocess(path)
    views = torch.cat([x, x.flip(-1)])  # flip TTA
    per_arch = [
        torch.stack([torch.sigmoid(m(views)).mean(0) for m in models[arch]]).mean(0)
        for arch in config["archs"]
    ]
    raw = torch.stack(per_arch).mean(0)
    temps = torch.tensor([config["temperatures"][k] for k in labels])
    calibrated = torch.sigmoid(torch.logit(raw.clamp(1e-6, 1 - 1e-6)) / temps)
    cutoffs = {k: config["thresholds_calibrated"][k]["Youden J"] for k in labels}
    return {k: (round(float(s), 4), float(s) >= cutoffs[k]) for k, s in zip(labels, calibrated)}


print(predict("chest_xray.png"))  # {finding: (calibrated score, flagged)}
```

This mirrors `src/models/inference.py` in the repository, which also serves the model as a FastAPI service with Grad-CAM heatmaps (the last convolutional feature map of the five DenseNet-121 models, averaged).

## Team

Ha Anna Maria (team leader), Maksutova Aibike, Zaripov Damir, Mukhiddinova Malika and Sadullaeva Madina, Department of Computer Science and Engineering, Sogang University.

## Acknowledgements and license

- **NIH ChestX-ray14:** X. Wang, Y. Peng, L. Lu, Z. Lu, M. Bagheri and R. M. Summers, "ChestX-ray8: Hospital-scale Chest X-ray Database and Benchmarks on Weakly-Supervised Classification and Localization of Common Thorax Diseases", CVPR 2017. Images and labels courtesy of the NIH Clinical Center.
- **CheXpert:** J. Irvin et al., "CheXpert: A Large Chest Radiograph Dataset with Uncertainty Labels and Expert Comparison", AAAI 2019. Used for external validation only.
- **Pretrained weights:** DenseNet-121 and EfficientNet-B0 ImageNet weights from torchvision.

The weights and code are released under the MIT License. Users must also follow the terms of use of NIH ChestX-ray14, the training data.
