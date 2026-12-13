[English](preprocessing.md) | [한국어](preprocessing.ko.md)

# Image Preprocessing Pipeline

What happens to an NIH ChestX-ray14 image between the PNG file and the model, why each step is there, and what we checked.

The code that does this:

- `src/data/dataset.py`: reads, enhances and resizes every image once, stores the cache and applies the quality filter.
- `src/models/train.py` (`gpu_augment`): training augmentation.
- `src/models/architectures.py` (`to_model_input`): 3 channels and ImageNet normalization.
- `src/models/inference.py` (`preprocess_tensor`): the same steps for the API, with the order read from the model bundle.
- `src/config.py`: all values.

The pipeline below matches that code as of 6 December 2026. If a value changes there, update this page.

The figures and the sample measurements on this page come from the midterm analysis (October 2026, `scripts/make_preprocessing_figures.py`). At that time CLAHE ran *after* the resize, and the quality check used brightness only. The final training code changed both, as described below. The figures still show what CLAHE does to an image.

## TL;DR

- **Once, before training:** decode the PNG as grayscale → CLAHE on the original 1024×1024 image (clip limit 2.0, 8×8 tiles) → resize to 224×224 (`INTER_AREA`) → store as `uint8` in `images_224_clahe.npy`.
- **Per batch, on the GPU:** [training only: random rotation/scale/shift/flip and contrast/brightness] → ÷255 → copy to 3 channels → ImageNet mean/std. The model gets a `float32` tensor of shape 3×224×224.
- Validation, test, and API inference use the same steps without augmentation, so the same image always gives the same tensor.
- **Quality check:** 5 of 112,120 images were removed, all for low contrast (standard deviation of brightness below 10). No image was too dark, too bright, or unreadable.
- **Order matters:** CLAHE runs *before* resizing. Running it after resizing changes the input by about 5 grey levels per pixel (measured at the midterm), so inference must use the same order.
- **CLAHE was tested:** retraining fold 0 without CLAHE made no measurable difference in AUROC ([resolution and CLAHE experiment](../model-evaluation-results.md#resolution-and-clahe-experiment)). The model keeps CLAHE because it was trained with it.

## Pipeline

**Figure:** `01_pipeline_overview.png` (diagram) and `02_pipeline_steps.png` (one image through every step with its histogram). Both show the midterm order, with CLAHE after the resize.

| # | Step | Setting | Code | Why |
| --- | --- | --- | --- | --- |
| 1 | Decode | `cv2.IMREAD_GRAYSCALE`; NIH PNGs are 1024×1024, 8-bit | `dataset.py`, `load_and_preprocess` | X-rays have one channel. 71 of 4,999 sample files (1.4%) are stored as RGBA; reading as grayscale handles them. |
| 2 | CLAHE | `clipLimit=2.0`, `tileGridSize=(8, 8)` on the original image, so each tile is 128×128 px | `dataset.py`, `load_and_preprocess` | Raises local contrast in dense regions (mediastinum, behind the heart, below the diaphragm) without blowing out the lungs. See below. |
| 3 | Resize | 224×224, `INTER_AREA` | `dataset.py`, `load_and_preprocess` | Input size of the ImageNet-pretrained models. `INTER_AREA` averages pixel blocks, which gives the least aliasing when shrinking about 4.6×. The images are square, so nothing is stretched. |
| 4 | Quality check | Mean μ and standard deviation σ of the resized image *without* CLAHE; keep 20 ≤ μ ≤ 235 and σ ≥ 10. Unreadable files fail too. | `dataset.py`, `apply_quality_filter` | Drop blank, badly exposed, flat, or broken files. Measured before any contrast change. |
| 5 | Store | `uint8` array `images_224_clahe.npy` + brightness statistics `quality_stats.csv` | `dataset.py`, `build_cache` | Decoding 42 GB of PNGs every epoch is too slow. Training reads the array through a memory map. |
| 6 | Augmentation | Rotation ±10°, scale 0.9–1.1, shift ±5% (±11 px), horizontal flip with p = 0.5, contrast ×(0.85–1.15), brightness ±0.1; bilinear, border pixels repeated | `train.py`, `gpu_augment` | **Training only.** Imitates differences in patient position and exposure, and reduces overfitting. Runs on the GPU, on the whole batch. |
| 7 | Scale and channels | ÷255 → [0, 1]; the gray image is copied into R, G, and B | `train.py`, `architectures.py` (`to_model_input`) | Pretrained weights expect 3 channels. |
| 8 | Normalize | mean (0.485, 0.456, 0.406), std (0.229, 0.224, 0.225) | `architectures.py`, `to_model_input` | Match the statistics the ImageNet weights were trained with. |

Output: `float32`, shape 3×224×224. Values can range from −2.12 (black) to 2.64 (white).

Steps 1–5 run once. Steps 6–8 run for every batch. Changing the CLAHE settings means rebuilding the cache; the file name records whether CLAHE was used (`images_224_clahe.npy` or `images_224_raw.npy`).

## CLAHE

CLAHE (Contrast Limited Adaptive Histogram Equalization) splits the image into tiles and equalizes the histogram of each tile separately. The *clip limit* caps how much contrast a tile may gain, so noise in flat areas is not amplified too much. Neighbouring tiles are blended with bilinear interpolation, so no tile edges appear.

### Settings

**Figure:** `06_clahe_parameters.png`.

- **Clip limit 2.0, 8×8 tiles** are the values used in the OpenCV CLAHE tutorial, a common starting point.
- Clip limits of 4 and 8 make lung texture look harsh and amplify noise in soft tissue.
- 16×16 tiles on a 224×224 image are only 14 px wide, and the result looks blotchy. 2×2 tiles behave almost like a global adjustment.
- Global histogram equalization (`cv2.equalizeHist`) brightens the whole image and washes out the lungs, so we did not use it.

These settings were **not tuned** on validation results. We picked them before training.

### Before and after

**Figures:** `03_clahe_before_after.png` (six findings), `04_clahe_nodule_examples.png` (Nodule), `05_clahe_lesion_zoom.png` (Mass with NIH bounding boxes, zoomed), `07_intensity_histograms.png` (all sample images).

What we see:

- **Lungs:** vessels, airway walls, and rib edges look sharper.
- **Dense regions:** the mediastinum, the area behind the heart, and the area below the diaphragm show more structure, because these regions get their own tile histograms instead of being pushed to white.
- **Mass with bounding box:** in all three boxed Mass cases in our sample, the edge between the lesion and the surrounding lung looks clearer to us after CLAHE.
- **Nodule:** NIH does not give a location for most Nodule images (none in our sample has a bounding box), so we cannot say whether a nodule became more visible. Size is also a problem. At 224×224 one pixel is about 1.9 mm (median field width 420 mm ÷ 224), so a 1 cm nodule covers only about 5 pixels. This may be part of why Nodule is one of the weakest classes (validation AUROC 0.747 at the midterm, 0.767 on the test split for the final ensemble). The 320×320 experiment supports this: Nodule gained the most AUROC.
- **Side effects:** noise and film grain in flat areas are amplified, burned-in text and markers (`L`, `PORTABLE`) become brighter, and black borders become dark grey (≈3) instead of 0.

Numbers over the 4,999 sample images, at 224×224, with CLAHE after the resize (midterm order):

| Measure | Before CLAHE | After CLAHE |
| --- | ---: | ---: |
| Median of mean brightness | 126.2 | 137.9 |
| Median global contrast (std of pixel values) | 60.0 | 63.0 |
| Images with higher contrast after CLAHE | – | 83.1% |

> These are visual observations and image statistics. They do not show that CLAHE helps diagnosis or the model. Two later checks measured it:
>
> - On NIH images with lesion boxes, CLAHE did not raise lesion contrast consistently, and lowered it for Cardiomegaly in 88% of boxes ([CLAHE visibility](../model-evaluation-results.md#clahe-visibility)).
> - Retraining fold 0 without CLAHE made no measurable difference in AUROC ([resolution and CLAHE experiment](../model-evaluation-results.md#resolution-and-clahe-experiment)).

## Quality check

**Figure:** `10_brightness_quality_check.png`.

- **Rule:** mean and standard deviation of brightness of the resized 224×224 image without CLAHE. Mean below 20 = too dark, above 235 = too bright, standard deviation below 10 = low contrast. Files that cannot be decoded also fail. Failed images get `keep = False` and are left out of training, validation, and test.
- **Full dataset** (final training run, [`quality_filter_report.txt`](../results/quality_filter_report.txt)): 112,120 images, **5 removed**, all for low contrast. None was too dark, too bright, or unreadable.
- **Sample** (midterm, `images_001`, 4,999 images, raw 1024×1024): mean brightness ranges from 58 to 216; 98% of images are between 88 and 180. No image comes close to either brightness threshold.
- The rule and its thresholds were fixed before comparing models. Do not adjust them based on test results.

What the check does **not** catch:

- `00001085_000.png` is labelled `PA` but is a **lateral** view.
- Unusually framed images pass too: the darkest image in our sample (μ = 58) is a small, tilted film inside a wide black border, and another dark one is a zoomed-in supine portable film.
- Catching these needs a different check (view or body-part classifier, or manual review). This is out of scope for the project.

**Two brightness groups.** The brightness histogram has two peaks, around 110 and around 160. PA and AP images appear in both. PA images are slightly brighter (median 129.6 vs. 121.5 for AP). The peaks probably come from different scanners or post-processing; we did not investigate. CLAHE and normalization do not fully remove these global differences, so the model could use overall brightness as a shortcut. Grad-CAM and subgroup analysis should look out for this.

## Training augmentation

**Figure:** `09_training_augmentation.png`.

- Augmentation runs on the cached images, so after CLAHE. Each epoch gets a new random version of every training image. The figure shows the midterm augmentation, which ran before CLAHE and had no contrast or brightness change.
- **Border:** pixels at the edge are repeated into the empty area after a shift or rotation (`padding_mode="border"`). The midterm version mirrored the border instead, which made reflected copies of cables and edges.
- **Horizontal flip:** flipping moves the heart to the right and mirrors the `L` marker. The result is anatomically unusual. This may confuse findings that depend on left and right, such as Cardiomegaly. A run without flipping would show whether it helps.

## Training, validation, and inference give the same input

**Figure:** `08_resize_clahe_order.png`.

| Check | Result |
| --- | --- |
| Same image processed twice (validation path) | Identical tensors |
| Output shape, type, values | 3×224×224, `float32`, all finite, range [−2.10, 2.64] for the example image |
| API decoding (`PIL` `convert("L")`) vs. training decoding (`cv2.IMREAD_GRAYSCALE`) | Identical pixels for all 4,999 sample images, including the 71 RGBA files |
| Resize → CLAHE vs. CLAHE → resize (measured at the midterm) | Per-image mean difference: median 5.4 grey levels, 95th percentile 7.1. **Not interchangeable.** |
| API preprocessing vs. training preprocessing | `tests/models/test_predict_logic.py` checks that the standalone prediction script gives the same pixels as `load_and_preprocess` |

The final models were trained with CLAHE before the resize. The deployed bundle's `inference_config.json` records this (copy in [`tests/models/data/inference_config.json`](../../tests/models/data/inference_config.json)):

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

The API reads this block in `prepare_ensemble_image` (`src/models/inference.py`) and passes the same settings to `preprocess_tensor`.

Not checked yet: how much JPEG uploads (lossy compression gives slightly different pixels than the original PNG) and DICOM input change the scores.

## Reproducing the figures

The figures follow the midterm pipeline (CLAHE after the resize). They were made from `images_001.tar.gz` (4,999 images, 1,335 patients) from the [NIH download page](https://nihcc.app.box.com/v/ChestXray-NIHCC), together with `Data_Entry_2017.csv` and `BBox_List_2017.csv`. The script also accepts the full Kaggle zip.

```bash
python scripts/make_preprocessing_figures.py --images <folder with PNGs or Kaggle zip> --metadata <Data_Entry_2017.csv> --bbox <BBox_List_2017.csv>
```

It needs `opencv-python-headless`, `numpy`, `pandas`, `matplotlib`, and `Pillow` from `requirements.txt` and takes about 3 minutes for 5,000 images. Example images are picked with seed 42.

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
| `08_resize_clahe_order.png` | Resize → CLAHE vs. CLAHE → resize |
| `09_training_augmentation.png` | Random training augmentations |
| `10_brightness_quality_check.png` | Brightness distribution with thresholds; darkest/brightest images |
| `summary.json` | All numbers on this page |
| `examples_used.csv` | Which images appear in which figure |
| `per_image_stats.csv` | Brightness, contrast, and checks for every image |

## Limitations and open questions

1. **CLAHE settings were not tuned.** Removing CLAHE made no measurable difference on fold 0; other settings were not tried.
2. **The quality check is a safety net only.** It does not detect wrong view, wrong body part, or rotation.
3. **224×224 is coarse for small findings.** A 1 cm nodule is about 5 pixels. Training at 320×320 raised AUROC, mostly for small findings, at 39% more CPU time per model ([experiment](../model-evaluation-results.md#resolution-and-clahe-experiment)). The deployed model stays at 224×224.
4. **The figures come from one archive** and from the midterm pipeline. `images_001` has 1,335 patients and no Nodule bounding boxes. The full-dataset counts come from the final training run.
5. **Horizontal flip** creates anatomically unusual training images; its effect is not measured.
