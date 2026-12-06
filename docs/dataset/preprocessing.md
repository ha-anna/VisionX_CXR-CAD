# Image Preprocessing Pipeline

What happens to an NIH ChestX-ray14 image between the PNG file and the model, why each step is there, and what we checked.

Three files do the work: `src/data/dataset.py` builds the cached training images once, `src/models/train.py` prepares each training batch, and `src/models/inference.py` prepares each API upload. Training takes its settings from `src/config.py`; the API takes them from the model bundle's `inference_config.json`. This page matches the code as of 7 December 2026. If a step changes, update this page and `scripts/make_preprocessing_figures.py`. The script reads its settings from `src/config.py`, but it repeats the steps themselves.

## TL;DR

- **Offline, once** (`src/data/dataset.py`): read the PNG as grayscale → CLAHE on the full 1024×1024 image (clip limit 2.0, 8×8 tiles) → resize to 224×224 (`INTER_AREA`) → store as `uint8` in `images_224_clahe.npy`. The quality statistics are taken from the same image before CLAHE.
- **Quality filter:** keep images whose mean brightness is between 20 and 235 and whose standard deviation is at least 10. It removed 5 of 112,120 images, all for low contrast.
- **Every training batch** (`src/models/train.py`, on the GPU): ÷255 → random rotation, scale, shift, horizontal flip, contrast and brightness → copy to 3 channels → ImageNet mean/std. The model gets a `float32` tensor of shape 3×224×224.
- **Validation, test, and the API** use the same steps without the random augmentation. The API applies CLAHE and the resize to each upload with the bundle's settings, then scores the image and its mirror image.
- **Order:** CLAHE runs before resizing everywhere. The other order changes each image by about 5 grey levels per pixel on average, so the two are not interchangeable.
- **Does CLAHE help?** In a fold-0 experiment, training without CLAHE gave the same validation AUROC within the confidence interval. Lesion contrast rose in about half of the boxed cases and fell in the other half. CLAHE stays because the deployed models were trained with it.

## Pipeline

**Figures:** `01_pipeline_overview.png` (diagram) and `02_pipeline_steps.png` (one image through every step, with its histogram).

| # | Step | Setting | Code | Why |
| --- | --- | --- | --- | --- |
| 1 | Read | `cv2.IMREAD_GRAYSCALE`; NIH PNGs are 1024×1024, 8-bit | `load_and_preprocess` in `src/data/dataset.py` | X-rays have one channel. 71 of 4,999 sample files (1.4%) are stored as RGBA; reading as grayscale handles them. |
| 2 | Quality statistics | Mean and standard deviation of the image resized to 224×224, before CLAHE | `load_and_preprocess`, `build_cache` → `meta/quality_stats.csv` | Taken before CLAHE, because CLAHE stretches contrast and would make a nearly blank image look normal. |
| 3 | CLAHE | `clipLimit=2.0`, `tileGridSize=(8, 8)` on the 1024×1024 image, so each tile is 128×128 px | `load_and_preprocess` | Raises local contrast in dense regions (mediastinum, behind the heart, below the diaphragm) without blowing out the lungs. See below. |
| 4 | Resize | 224×224, `INTER_AREA` | `load_and_preprocess` | Input size of the ImageNet-pretrained DenseNet-121 and EfficientNet-B0. `INTER_AREA` averages pixel blocks, which gives the least aliasing when shrinking about 4.6×. The images are square, so nothing is stretched. |
| 5 | Store | `uint8` array `images_224_clahe.npy` (about 5.6 GB) for all 112,120 images | `build_cache` | Decoding 42 GB of PNGs every epoch is too slow. `CXRDataset` reads the array through a memory map. CLAHE is baked into the array, so changing its settings means rebuilding the cache. |
| 6 | Quality filter | Mean < 20, mean > 235, std < 10, or unreadable → `keep = False` | `apply_quality_filter` | Removes blank, badly exposed, or broken files. `make_splits` uses only kept images. See [Quality check](#quality-check). |
| 7 | Scale | ÷255 → [0, 1] | `src/models/train.py` | The model works on floats in [0, 1]. |
| 8 | Augmentation | Rotation ±10°, scale 0.9–1.1, shift ±5% (±11 px), horizontal flip with p = 0.5; bilinear sampling, edge pixels repeated at the border; then contrast ×0.85–1.15 around mid-grey and brightness ±0.1, clipped to [0, 1] | `gpu_augment` in `src/models/train.py` | **Training only.** Imitates differences in patient position and exposure and reduces overfitting. |
| 9 | Channels and normalization | Gray copied into R, G, and B; mean (0.485, 0.456, 0.406), std (0.229, 0.224, 0.225) | `to_model_input` in `src/models/architectures.py` | The pretrained weights expect 3 channels with ImageNet statistics. |

Output: `float32`, shape 3×224×224. Values range from −2.12 (black in the R channel) to 2.64 (white in the B channel).

Steps 1–6 run once for the whole dataset (`prepare_dataset`). Steps 7–9 run on every batch; step 8 runs only during training.

### The API

Each upload goes through `src/api/uploads.py` and `src/models/inference.py`:

1. **Check:** Pillow checks the format (PNG or JPEG) and the image size. It does not produce the model input.
2. **DICOM:** files are converted to an 8-bit grayscale image first (`src/api/dicom.py`). Patient identifiers are removed, the modality and window (VOI) lookup tables are applied, MONOCHROME1 images are inverted, the values are scaled to 0–255, and frontal images are turned to the usual orientation. Compressed, multi-frame, colour, and burned-in-text files are refused. See [DICOM uploads](../api/endpoints.md#dicom-uploads).
3. **Decode:** `decode_grayscale` uses `cv2.imdecode` with `cv2.IMREAD_GRAYSCALE`, the same OpenCV reader as training. For JPEG it also applies the EXIF orientation.
4. **Preprocess:** `preprocess_tensor` applies CLAHE, the resize, ÷255, the 3 channels, and ImageNet mean/std with the bundle's settings.
5. **Score:** all ten models score the image and its horizontal mirror image (test-time augmentation), and the scores are averaged.

The bundle's preprocessing block (`models/2026_11_23_ensemble/inference_config.json`):

```json
"preprocessing": {
  "read": "grayscale",
  "clahe": {"clipLimit": 2.0, "tileGridSize": [8, 8], "applied_before_resize": true},
  "resize": [224, 224],
  "interpolation": "INTER_AREA",
  "scale": "x / 255",
  "channels": "grayscale replicated to 3 channels",
  "normalize_mean": [0.485, 0.456, 0.406],
  "normalize_std": [0.229, 0.224, 0.225]
}
```

`prepare_ensemble_image` maps this block onto the settings `preprocess_tensor` takes (`clip_limit`, `tile_grid_size`, `apply_before_resize`), and `validate_preprocessing` rejects missing or invalid values. `"applied_before_resize": true` is what makes the API match the training cache.

## CLAHE

CLAHE (Contrast Limited Adaptive Histogram Equalization) splits the image into tiles and equalizes the histogram of each tile separately. The *clip limit* caps how much contrast a tile may gain, so noise in flat areas is not amplified too much. Neighbouring tiles are blended with bilinear interpolation, so no tile edges appear.

> The observations in this section come from an earlier version of the figures, which applied CLAHE after resizing. The script now follows the deployed order. Check the observations against the regenerated figures (see [Reproducing the figures](#reproducing-the-figures)).

### Settings

**Figure:** `06_clahe_parameters.png`.

- **Clip limit 2.0, 8×8 tiles** are the values used in the OpenCV CLAHE tutorial, a common starting point.
- On the 1024×1024 image each tile is 128×128 px, about an eighth of the chest's width.
- Clip limits of 4 and 8 make lung texture look harsh and amplify noise in soft tissue.
- 16×16 tiles give a blotchy result. 2×2 tiles behave almost like a global adjustment.
- Global histogram equalization (`cv2.equalizeHist`) brightens the whole image and washes out the lungs, so we did not use it.

These settings were **not tuned** on validation results. We picked them before training.

### Before and after

**Figures:** `03_clahe_before_after.png` (six findings), `04_clahe_nodule_examples.png` (Nodule), `05_clahe_lesion_zoom.png` (Mass with NIH bounding boxes, zoomed), `07_intensity_histograms.png` (all sample images). `summary.json` (`clahe_effect_224`) has the median brightness and contrast before and after CLAHE.

What we saw:

- **Lungs:** vessels, airway walls, and rib edges look sharper.
- **Dense regions:** the mediastinum, the area behind the heart, and the area below the diaphragm show more structure, because these regions get their own tile histograms instead of being pushed to white.
- **Mass with bounding box:** in all three boxed Mass cases in our sample, the edge between the lesion and the surrounding lung looked clearer to us after CLAHE.
- **Nodule:** NIH does not give a location for most Nodule images (none in our sample has a bounding box), so the figures cannot show whether a nodule became more visible. Size is also a problem. At 224×224 one pixel is about 1.9 mm (median field width 420 mm ÷ 224), so a 1 cm nodule covers only about 5 pixels.
- **Side effects:** noise and film grain in flat areas are amplified, burned-in text and markers (`L`, `PORTABLE`) become brighter, and black borders become dark grey instead of 0.

### Measured effect

- **Lesion visibility:** on the NIH images with lesion boxes, CLAHE with the deployed settings on the full-resolution image raised the lesion's contrast-to-noise ratio in about half of the Effusion and Nodule cases and lowered it in most Cardiomegaly cases. See [CLAHE visibility](../model-evaluation-results.md#clahe-visibility).
- **Accuracy:** the [fold-0 resolution and CLAHE experiment](../results/resolution_clahe_results.md) trained DenseNet-121 again without CLAHE. Validation AUROC was 0.8322 without CLAHE vs. 0.8296 with it (difference +0.0026, 95% CI −0.0022 to +0.0073), so the experiment found no measurable difference.
- **Why it stays:** the ten deployed models were trained with CLAHE. Removing it would mean retraining all of them and fitting new temperatures and cutoffs.

## Quality check

**Figure:** `10_brightness_quality_check.png`.

- **Rule:** mean and standard deviation of the image resized to 224×224, before CLAHE. Mean below 20 = too dark, above 235 = too bright, standard deviation below 10 = low contrast. Files OpenCV cannot read fail too. Failed images stay in the metadata with `keep = False`, and the patient-wise split leaves them out of training, validation, and test.
- **Full dataset:** 112,120 images, **5 removed**, all for low contrast. None was too dark, too bright, or unreadable ([report](../results/quality_filter_report.txt), [histogram](../results/quality_filter_hist.png)).
- **Sample** (`images_001`, 4,999 images): mean brightness ranges from 58 to 216; 98% of images are between 88 and 180. No image comes close to either brightness threshold. These were measured on the 1024×1024 image; `INTER_AREA` keeps the mean to within 0.02 grey levels, so they hold for the 224×224 version too.
- The rule and its thresholds were fixed before comparing models. Do not adjust them based on test results.

What the check does **not** catch:

- `00001085_000.png` is labelled `PA` but is a **lateral** view.
- Unusually framed images pass too: the darkest image in our sample (mean 58) is a small, tilted film inside a wide black border, and another dark one is a zoomed-in supine portable film.
- Catching these needs a different check (view or body-part classifier, or manual review). This is out of scope for the project.

**Two brightness groups.** The brightness histogram has two peaks, around 110 and around 160. PA and AP images appear in both. PA images are slightly brighter (median 129.6 vs. 121.5 for AP). The peaks probably come from different scanners or post-processing; we did not investigate. CLAHE and normalization do not fully remove these global differences, so the model could use overall brightness as a shortcut. Grad-CAM and subgroup analysis should look out for this.

## Training augmentation

**Figure:** `09_training_augmentation.png`.

- **After CLAHE:** augmentation changes the cached CLAHE image. CLAHE therefore always sees the original geometry, and the contrast and brightness changes imitate differences in exposure on top of it. Each batch gets a new random version of every training image.
- **Border:** areas that move in from outside the image are filled by repeating the edge pixels (`padding_mode="border"`), which draws short streaks along the image edge. An earlier version of this page described a mirrored border; the training code never used one.
- **Horizontal flip:** flipping moves the heart to the right and mirrors the `L` marker. The result is anatomically unusual and may confuse findings that depend on left and right, such as Cardiomegaly. The API also averages each image with its mirror image, so the deployed model is used on both orientations. The effect of flipping has not been measured on its own.

## Training, validation, and inference give the same input

**Figure:** `08_resize_clahe_order.png`.

| Check | Result |
| --- | --- |
| Same image processed twice (validation path) | Identical tensors (`summary.json`, `model_input_check`) |
| Output shape, type, values | 3×224×224, `float32`, all finite |
| Training decoding vs. API decoding | Both use OpenCV's grayscale decoder (`cv2.imread` / `cv2.imdecode`) on the same PNG bytes, followed by the same CLAHE and resize calls in the same order |
| API preprocessing | `tests/models/test_preprocessing.py` checks shape, identical channels, determinism, RGB vs. grayscale input, and fixed expected values for both CLAHE orders |
| CLAHE → resize (used) vs. resize → CLAHE | Per-image mean difference on the 4,999 sample images: median 5.4 grey levels, 95th percentile 7.1. **Not interchangeable.** |

Not checked yet: JPEG uploads (lossy compression gives slightly different pixels than the original PNG) and DICOM files from other hospitals (their windowing and scaling differ from how NIH made its PNGs).

## Reproducing the figures

The figures were made from `images_001.tar.gz` (4,999 images, 1,335 patients) from the [NIH download page](https://nihcc.app.box.com/v/ChestXray-NIHCC), together with `Data_Entry_2017.csv` and `BBox_List_2017.csv`. The script also accepts the full Kaggle zip.

```bash
python scripts/make_preprocessing_figures.py --images <folder with PNGs or Kaggle zip> --metadata <Data_Entry_2017.csv> --bbox <BBox_List_2017.csv>
```

Run it from a checkout of the repository: it reads the pipeline settings from `src/config.py`. It needs `opencv-python-headless`, `numpy`, `pandas`, `matplotlib`, and `Pillow` from `requirements.txt` and takes about 3 minutes for 5,000 images. Example images are picked with seed 42.

> Figures made before 7 December 2026 applied CLAHE after resizing, augmented before CLAHE with a mirrored border, and checked brightness only. Delete them and run the script again.

Output goes to `outputs/preprocessing/`, which Git ignores. **Do not commit the figures:** they contain NIH images.

| File | Contents |
| --- | --- |
| `01_pipeline_overview.png` | Pipeline diagram |
| `02_pipeline_steps.png` | One image after each step, with histograms |
| `03_clahe_before_after.png` | Before/after CLAHE for six findings |
| `04_clahe_nodule_examples.png` | Before/after CLAHE for four Nodule images |
| `05_clahe_lesion_zoom.png` | Mass bounding boxes, full image and zoom, before/after |
| `06_clahe_parameters.png` | Clip limit and tile size comparison |
| `07_intensity_histograms.png` | Average histogram and per-image contrast, before/after |
| `08_resize_clahe_order.png` | CLAHE → resize (used) vs. resize → CLAHE |
| `09_training_augmentation.png` | Random training augmentations |
| `10_brightness_quality_check.png` | Brightness distribution with thresholds, low-contrast count; darkest/brightest images |
| `summary.json` | All numbers on this page |
| `examples_used.csv` | Which images appear in which figure |
| `per_image_stats.csv` | Brightness, contrast, and checks for every image |

## Limitations and open questions

1. **CLAHE made no measurable difference** to AUROC on fold 0, with one training run per variant. It stays because the deployed models were trained with it.
2. **CLAHE settings were not tuned.**
3. **The quality check is a safety net only.** It does not detect wrong view, wrong body part, or rotation.
4. **224×224 is coarse for small findings.** A 1 cm nodule is about 5 pixels. At 320×320, fold-0 validation AUROC rose by 0.0052 (95% CI +0.0007 to +0.0103) and Nodule test AUROC by 0.030. This is not deployed: it needs ten new models, new temperatures and cutoffs, and a new latency check.
5. **The figures come from one archive.** `images_001` has 1,335 patients and no Nodule bounding boxes. The full-dataset counts come from `quality_filter_report.txt`.
6. **Horizontal flip and repeated-edge borders** create unusual training images; their effect is not measured.
7. **Uploads from other sources** (JPEG, DICOM from other hospitals) can have pixel values that differ from the NIH PNGs. The effect on scores has not been measured; see [External validation](../model-evaluation-results.md#external-validation) for how the model does on another dataset.
