"""Central configuration. Every path can be overridden with an environment variable."""

import os
from dataclasses import dataclass, field
from pathlib import Path

DISEASES = [
    "Atelectasis",
    "Cardiomegaly",
    "Effusion",
    "Infiltration",
    "Mass",
    "Nodule",
    "Pneumonia",
    "Pneumothorax",
    "Consolidation",
    "Edema",
    "Emphysema",
    "Fibrosis",
    "Pleural_Thickening",
    "Hernia",
]
NUM_CLASSES = len(DISEASES)
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)


def _env(name, default):
    return os.environ.get(name, default)


@dataclass
class Config:
    # ---- paths ----
    nih_root: str = _env("NIH_ROOT", "/content/nih")
    work_dir: str = _env("WORK_DIR", "/content/drive/MyDrive/cxr_cad")
    local_cache_dir: str = _env("LOCAL_CACHE_DIR", "/content/cache")

    # ---- preprocessing ----
    img_size: int = 224
    use_clahe: bool = True
    clahe_clip: float = 2.0
    clahe_tile: int = 8
    # quality filter (applied to the raw, resized image; check the histogram and tune)
    bright_min: float = 20.0
    bright_max: float = 235.0
    std_min: float = 10.0

    # ---- splitting ----
    test_size: float = 0.15
    n_folds: int = 5
    seed: int = 42

    # ---- training ----
    archs: tuple = ("densenet121", "efficientnet_b0")
    lr: dict = field(
        default_factory=lambda: {
            "densenet121": 1e-4,
            "efficientnet_b0": 3e-4,
            "efficientnet_b4": 2e-4,
        }
    )
    batch_size: int = 64
    weight_decay: float = 1e-4
    epochs: int = 30
    patience: int = 5
    num_workers: int = min(8, os.cpu_count() or 2)
    gamma_candidates: tuple = (0.0, 1.0, 2.0)
    gamma_folds: tuple = (0,)  # folds used for the gamma experiment
    # "ratio" = neg/pos (as in the assignment table); "sqrt" = sqrt(neg/pos), usually better
    # calibrated
    pos_weight_mode: str = "sqrt"
    pos_weight_max: float = 50.0
    # GPU augmentation
    aug_hflip: bool = True
    aug_rotate: float = 10.0  # degrees
    aug_translate: float = 0.05  # fraction of image size
    aug_scale: float = 0.10
    aug_contrast: float = 0.15

    # ---- analysis ----
    n_error_cases: int = 6
    cam_fold: int = 0

    # ---- helpers ----
    def work(self, *parts) -> Path:
        p = Path(self.work_dir).joinpath(*parts)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def cache_name(self) -> str:
        return f"images_{self.img_size}_{'clahe' if self.use_clahe else 'raw'}.npy"

    @property
    def cache_path_local(self) -> Path:
        return Path(self.local_cache_dir).joinpath(self.cache_name)

    @property
    def cache_path_drive(self) -> Path:
        return self.work("cache") / self.cache_name

    def __post_init__(self):
        Path(self.local_cache_dir).mkdir(parents=True, exist_ok=True)
