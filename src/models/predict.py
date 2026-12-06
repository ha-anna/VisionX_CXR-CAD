"""Standalone single-image prediction + Top-1 Grad-CAM (the model behind the VisionX viewer)."""

import argparse
import json
import time
from pathlib import Path

import cv2
import numpy as np

from src.config import DISEASES, Config

DEFAULT_CRITERION = "Youden J"


def read_image_gray(path) -> np.ndarray:
    """PNG/JPEG -> uint8 (H, W). DICOM (.dcm) is best-effort."""
    p = str(path)
    if p.lower().endswith((".dcm", ".dicom")):
        import pydicom  # type: ignore[import-not-found]

        ds = pydicom.dcmread(p)
        a = ds.pixel_array.astype(np.float32)
        a = a * float(getattr(ds, "RescaleSlope", 1) or 1) + float(
            getattr(ds, "RescaleIntercept", 0) or 0
        )
        lo, hi = np.percentile(a, [0.5, 99.5])
        a = np.clip((a - lo) / max(hi - lo, 1e-6), 0.0, 1.0)
        if str(getattr(ds, "PhotometricInterpretation", "")).upper() == "MONOCHROME1":
            a = 1.0 - a
        return (a * 255).astype(np.uint8)
    img = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise ValueError(f"cannot read image: {p}")
    return img


def preprocess(gray: np.ndarray, cfg: Config) -> np.ndarray:
    """CLAHE on the full-resolution image, then INTER_AREA resize."""
    if cfg.use_clahe:
        gray = cv2.createCLAHE(
            clipLimit=cfg.clahe_clip, tileGridSize=(cfg.clahe_tile, cfg.clahe_tile)
        ).apply(gray)
    return cv2.resize(gray, (cfg.img_size, cfg.img_size), interpolation=cv2.INTER_AREA)


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def calibrate(p_raw: np.ndarray, final_cfg: dict) -> np.ndarray:
    """Per-finding temperature scaling with the temperatures fitted on OOF predictions."""
    t = np.array([final_cfg["temperatures"][d] for d in DISEASES])
    return 1.0 / (1.0 + np.exp(-_logit(np.asarray(p_raw, dtype=np.float64)) / t))


def decide(p_cal: np.ndarray, final_cfg: dict, criterion: str = DEFAULT_CRITERION):
    """Returns (cutoffs (14,), flagged (14,) bool). Flagged when score >= cutoff."""
    cut = np.array([final_cfg["thresholds_calibrated"][d][criterion] for d in DISEASES])
    return cut, np.asarray(p_cal) >= cut


def build_result(p_raw, final_cfg, criterion=DEFAULT_CRITERION, finding=None):
    """Scores, cutoffs, flags and the Top-1 finding as a JSON-serialisable dict."""
    p_cal = calibrate(p_raw, final_cfg)
    cut, flagged = decide(p_cal, final_cfg, criterion)
    top = DISEASES.index(finding) if finding else int(np.argmax(p_cal))
    rows = [
        {
            "finding": d,
            "score": round(float(p_cal[i]), 4),
            "score_raw": round(float(p_raw[i]), 4),
            "cutoff": round(float(cut[i]), 4),
            "flagged": bool(flagged[i]),
        }
        for i, d in enumerate(DISEASES)
    ]
    return {
        "criterion": criterion,
        "n_flagged": int(flagged.sum()),
        "top1": {
            "finding": DISEASES[top],
            "score": rows[top]["score"],
            "cutoff": rows[top]["cutoff"],
            "flagged": rows[top]["flagged"],
        },
        "findings": sorted(rows, key=lambda r: -r["score"]),
    }, top


class Predictor:
    """Loads every fold checkpoint once; predict() can then be called for many images."""

    def __init__(self, work_dir, model_version="unversioned", device=None):
        import torch

        from src.evaluation.evaluate import _device, load_model
        from src.models.architectures import get_target_layer
        from src.xai.gradcam import GradCAM

        self.cfg = Config(work_dir=str(work_dir))
        self.final = json.loads((self.cfg.work("results") / "final_config.json").read_text())
        self.model_version = model_version
        self.device = device or _device()
        self.models = {
            arch: [
                load_model(self.cfg, arch, self.final["gamma"], f, self.device)
                for f in range(self.cfg.n_folds)
            ]
            for arch in self.final["archs"]
        }
        self.cams = (
            [GradCAM(m, get_target_layer(m, "densenet121")) for m in self.models["densenet121"]]
            if "densenet121" in self.models
            else []
        )
        self._torch = torch

    def _input(self, g224):
        from src.models.architectures import to_model_input

        x = self._torch.from_numpy(g224).float().div(255).view(1, 1, *g224.shape).to(self.device)
        return to_model_input(x)

    def _ensemble_probs(self, x):
        torch = self._torch
        per_arch = []
        with torch.no_grad():
            for arch, models in self.models.items():
                ps = []
                for m in models:
                    p = torch.sigmoid(m(x).float())
                    if self.final["use_tta"]:
                        p = 0.5 * (p + torch.sigmoid(m(x.flip(-1)).float()))
                    ps.append(p[0].cpu().numpy())
                per_arch.append(np.mean(ps, axis=0))
        return np.mean(per_arch, axis=0)

    def _top1_cam(self, x, class_idx):
        cams = [cam(x, class_idx)[0] for cam in self.cams]
        cam = np.mean(cams, axis=0)
        cam = cam - cam.min()
        return cam / (cam.max() + 1e-8)

    def predict(
        self, image_path, out_dir=None, finding=None, criterion=DEFAULT_CRITERION, with_cam=True
    ):
        g224 = preprocess(read_image_gray(image_path), self.cfg)
        x = self._input(g224)
        t0 = time.perf_counter()
        p_raw = self._ensemble_probs(x)
        if self.device.type == "cuda":
            self._torch.cuda.synchronize()
        elapsed_ms = (time.perf_counter() - t0) * 1000
        result, top = build_result(p_raw, self.final, criterion, finding)
        result.update(
            {
                "model_version": self.model_version,
                "image": str(image_path),
                "archs": list(self.models),
                "use_tta": bool(self.final["use_tta"]),
                "prediction_time_ms": round(elapsed_ms),
                "note": "Educational prototype - not for clinical diagnosis.",
            }
        )
        if out_dir is not None:
            out = Path(out_dir)
            out.mkdir(parents=True, exist_ok=True)
            if with_cam and self.cams:
                from src.xai.gradcam import overlay

                cam = self._top1_cam(x, top)
                png = out / f"gradcam_top1_{DISEASES[top]}.png"
                cv2.imwrite(str(png), np.ascontiguousarray(overlay(g224, cam)[:, :, ::-1]))
                result["gradcam_png"] = str(png)
            (out / "prediction.json").write_text(json.dumps(result, indent=2))
        return result


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--image", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--out", default="prediction_out")
    ap.add_argument("--model-version", default="unversioned")
    ap.add_argument("--finding", choices=DISEASES, default=None)
    ap.add_argument(
        "--criterion", default=DEFAULT_CRITERION, choices=["Youden J", "Sens 90%", "Spec 90%"]
    )
    ap.add_argument("--no-cam", action="store_true")
    a = ap.parse_args()
    res = Predictor(a.work_dir, a.model_version).predict(
        a.image, a.out, a.finding, a.criterion, not a.no_cam
    )
    print(json.dumps({k: v for k, v in res.items() if k != "findings"}, indent=2))
    for r in res["findings"]:
        print(
            f"{'*' if r['flagged'] else ' '} {r['finding']:<20} "
            f"{r['score']:.2f}  (cutoff {r['cutoff']:.2f})"
        )


if __name__ == "__main__":
    main()
