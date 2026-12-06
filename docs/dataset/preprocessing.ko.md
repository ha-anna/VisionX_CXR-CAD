[English](preprocessing.md) | [한국어](preprocessing.ko.md)

# 영상 전처리 파이프라인

NIH ChestX-ray14 영상이 PNG 파일에서 모델에 들어가기까지 어떤 처리를 거치는지, 각 단계가 왜 필요한지, 무엇을 확인했는지 정리했습니다.

이 처리를 하는 코드:

- `src/data/dataset.py`: 모든 영상을 한 번 읽고, 대비를 높이고, 크기를 조정해 캐시에 저장하며 품질 필터를 적용합니다.
- `src/models/train.py`(`gpu_augment`): 학습 증강.
- `src/models/architectures.py`(`to_model_input`): 3채널 변환과 ImageNet 정규화.
- `src/models/inference.py`(`preprocess_tensor`): API에서 같은 단계를 수행하며, 순서는 모델 번들에서 읽습니다.
- `src/config.py`: 모든 설정값.

아래 파이프라인은 2026년 12월 6일 기준 이 코드와 일치합니다. 코드의 값이 바뀌면 이 문서도 함께 수정하십시오.

이 문서의 그림과 샘플 측정값은 중간 분석(2026년 10월, `scripts/make_preprocessing_figures.py`)에서 나왔습니다. 당시에는 CLAHE를 크기 조정 *후에* 실행했고, 품질 검사는 밝기만 사용했습니다. 최종 학습 코드는 아래처럼 둘 다 바꾸었습니다. 그림은 여전히 CLAHE가 영상에 어떤 변화를 주는지 보여 줍니다.

## 요약

- **학습 전, 한 번:** PNG를 그레이스케일로 디코딩 → 원본 1024×1024 영상에 CLAHE(clip limit 2.0, 8×8 타일) → 224×224로 크기 조정(`INTER_AREA`) → `uint8`로 `images_224_clahe.npy`에 저장.
- **배치마다, GPU에서:** [학습 시에만: 무작위 회전/크기/이동/반전과 대비/밝기 변화] → ÷255 → 3채널로 복사 → ImageNet 평균/표준편차. 모델은 3×224×224 크기의 `float32` 텐서를 받습니다.
- 검증, 테스트, API 추론은 증강 없이 같은 단계를 사용하므로, 같은 영상은 항상 같은 텐서가 됩니다.
- **품질 검사:** 112,120장 중 5장이 제외되었으며, 모두 대비가 낮은 영상(밝기 표준편차 10 미만)이었습니다. 너무 어둡거나, 너무 밝거나, 읽을 수 없는 영상은 없었습니다.
- **순서가 중요합니다:** CLAHE는 크기 조정 *전에* 실행됩니다. 크기 조정 후에 실행하면 입력이 픽셀당 약 5 그레이 레벨 달라지므로(중간 분석에서 측정), 추론도 같은 순서를 사용해야 합니다.
- **CLAHE를 시험했습니다:** fold 0을 CLAHE 없이 다시 학습해도 AUROC에 측정 가능한 차이가 없었습니다([해상도와 CLAHE 실험](../model-evaluation-results.ko.md#해상도와-clahe-실험)). 모델이 CLAHE로 학습되었으므로 CLAHE를 유지합니다.

## 파이프라인

**그림:** `01_pipeline_overview.png`(다이어그램), `02_pipeline_steps.png`(한 영상이 각 단계를 거친 모습과 히스토그램). 둘 다 CLAHE를 크기 조정 후에 실행하는 중간 분석의 순서를 보여 줍니다.

| # | 단계 | 설정 | 코드 | 이유 |
| --- | --- | --- | --- | --- |
| 1 | 디코딩 | `cv2.IMREAD_GRAYSCALE`; NIH PNG는 1024×1024, 8비트 | `dataset.py`, `load_and_preprocess` | X선 영상은 채널이 하나입니다. 샘플 파일 4,999개 중 71개(1.4%)는 RGBA로 저장되어 있으며, 그레이스케일로 읽으면 처리됩니다. |
| 2 | CLAHE | 원본 영상에 `clipLimit=2.0`, `tileGridSize=(8, 8)`, 각 타일은 128×128 px | `dataset.py`, `load_and_preprocess` | 폐를 과도하게 밝히지 않으면서 밀도가 높은 부위(종격동, 심장 뒤, 횡격막 아래)의 국소 대비를 높입니다. 아래를 참고하십시오. |
| 3 | 크기 조정 | 224×224, `INTER_AREA` | `dataset.py`, `load_and_preprocess` | ImageNet으로 사전 학습된 모델의 입력 크기입니다. `INTER_AREA`는 픽셀 블록을 평균하므로 약 4.6배 축소할 때 앨리어싱이 가장 적습니다. 영상이 정사각형이라 늘어나는 부분이 없습니다. |
| 4 | 품질 검사 | CLAHE를 적용하지 *않은* 224×224 영상의 평균 μ와 표준편차 σ; 20 ≤ μ ≤ 235, σ ≥ 10만 유지. 읽을 수 없는 파일도 탈락합니다. | `dataset.py`, `apply_quality_filter` | 비어 있거나, 노출이 잘못되었거나, 대비가 없거나, 손상된 파일을 제외합니다. 대비를 바꾸기 전에 측정합니다. |
| 5 | 저장 | `uint8` 배열 `images_224_clahe.npy` + 밝기 통계 `quality_stats.csv` | `dataset.py`, `build_cache` | 42 GB의 PNG를 epoch마다 디코딩하면 너무 느립니다. 학습은 메모리 맵으로 배열을 읽습니다. |
| 6 | 증강 | 회전 ±10°, 크기 0.9–1.1, 이동 ±5%(±11 px), 확률 0.5의 좌우 반전, 대비 ×(0.85–1.15), 밝기 ±0.1; bilinear, 테두리 픽셀 반복 | `train.py`, `gpu_augment` | **학습 시에만.** 환자 자세와 노출의 차이를 흉내 내고 과적합을 줄입니다. GPU에서 배치 전체에 실행됩니다. |
| 7 | 스케일과 채널 | ÷255 → [0, 1]; 그레이스케일 영상을 R, G, B에 복사 | `train.py`, `architectures.py`(`to_model_input`) | 사전 학습 가중치는 3채널을 기대합니다. |
| 8 | 정규화 | 평균 (0.485, 0.456, 0.406), 표준편차 (0.229, 0.224, 0.225) | `architectures.py`, `to_model_input` | ImageNet 가중치를 학습할 때의 통계와 맞춥니다. |

출력: `float32`, 3×224×224. 값의 범위는 −2.12(검정)부터 2.64(흰색)까지입니다.

1–5단계는 한 번만 실행됩니다. 6–8단계는 배치마다 실행됩니다. CLAHE 설정을 바꾸면 캐시를 다시 만들어야 하며, 파일 이름에 CLAHE 사용 여부가 기록됩니다(`images_224_clahe.npy` 또는 `images_224_raw.npy`).

## CLAHE

CLAHE(Contrast Limited Adaptive Histogram Equalization, 대비 제한 적응형 히스토그램 평활화)는 영상을 타일로 나누고 타일마다 히스토그램을 따로 평활화합니다. *clip limit*는 타일이 얻을 수 있는 대비의 상한이므로, 평평한 영역의 잡음이 지나치게 증폭되지 않습니다. 이웃 타일은 bilinear 보간으로 섞이므로 타일 경계가 보이지 않습니다.

### 설정

**그림:** `06_clahe_parameters.png`.

- **Clip limit 2.0, 8×8 타일**은 OpenCV CLAHE 튜토리얼에서 사용하는 값으로, 흔히 쓰는 시작점입니다.
- Clip limit 4와 8은 폐 질감을 거칠게 만들고 연부 조직의 잡음을 증폭합니다.
- 224×224 영상에서 16×16 타일은 폭이 14 px에 불과해 결과가 얼룩덜룩해 보입니다. 2×2 타일은 전역 조정과 거의 같습니다.
- 전역 히스토그램 평활화(`cv2.equalizeHist`)는 영상 전체를 밝게 만들어 폐가 하얗게 날아가므로 사용하지 않았습니다.

이 설정은 검증 결과로 **튜닝하지 않았습니다**. 학습 전에 정했습니다.

### 전후 비교

**그림:** `03_clahe_before_after.png`(소견 6개), `04_clahe_nodule_examples.png`(결절), `05_clahe_lesion_zoom.png`(NIH 바운딩 박스가 있는 종괴, 확대), `07_intensity_histograms.png`(모든 샘플 영상).

관찰한 내용:

- **폐:** 혈관, 기도 벽, 갈비뼈 경계가 더 선명해 보입니다.
- **밀도가 높은 부위:** 종격동, 심장 뒤, 횡격막 아래 부위가 흰색으로 밀려나는 대신 각자의 타일 히스토그램을 가지므로 구조가 더 많이 보입니다.
- **바운딩 박스가 있는 종괴:** 샘플에서 박스가 있는 종괴 3건 모두, CLAHE 후 병변과 주변 폐의 경계가 저희 눈에는 더 뚜렷해 보였습니다.
- **결절:** NIH는 대부분의 결절 영상에 위치를 제공하지 않으므로(샘플의 결절 영상에는 바운딩 박스가 하나도 없음) 결절이 더 잘 보이게 되었는지는 말할 수 없습니다. 크기도 문제입니다. 224×224에서 한 픽셀은 약 1.9 mm(중앙 촬영 폭 420 mm ÷ 224)이므로 1 cm 결절은 약 5픽셀에 불과합니다. 결절이 가장 약한 클래스 중 하나(중간 분석의 검증 AUROC 0.747, 최종 앙상블의 테스트 AUROC 0.767)인 이유 중 하나일 수 있습니다. 320×320 실험이 이를 뒷받침합니다. 결절의 AUROC가 가장 많이 올랐습니다.
- **부작용:** 평평한 영역의 잡음과 필름 입자가 증폭되고, 영상에 새겨진 글자와 표지(`L`, `PORTABLE`)가 더 밝아지며, 검은 테두리가 0 대신 짙은 회색(≈3)이 됩니다.

샘플 영상 4,999장, 224×224, CLAHE를 크기 조정 후에 적용(중간 분석의 순서)한 수치:

| 측정값 | CLAHE 전 | CLAHE 후 |
| --- | ---: | ---: |
| 평균 밝기의 중앙값 | 126.2 | 137.9 |
| 전역 대비(픽셀 값 표준편차)의 중앙값 | 60.0 | 63.0 |
| CLAHE 후 대비가 높아진 영상 | – | 83.1% |

> 이는 시각적 관찰과 영상 통계입니다. CLAHE가 진단이나 모델에 도움이 된다는 것을 보여 주지는 않습니다. 이후 두 가지 검사로 측정했습니다.
>
> - 병변 박스가 있는 NIH 영상에서 CLAHE는 병변 대비를 일관되게 높이지 않았고, 심비대에서는 박스의 88%에서 대비를 낮추었습니다([CLAHE 가시성](../model-evaluation-results.ko.md#clahe-가시성)).
> - fold 0을 CLAHE 없이 다시 학습해도 AUROC에 측정 가능한 차이가 없었습니다([해상도와 CLAHE 실험](../model-evaluation-results.ko.md#해상도와-clahe-실험)).

## 품질 검사

**그림:** `10_brightness_quality_check.png`.

- **규칙:** CLAHE를 적용하지 않은 224×224 영상의 밝기 평균과 표준편차입니다. 평균 20 미만은 너무 어둡고, 235 초과는 너무 밝으며, 표준편차 10 미만은 대비가 낮은 영상입니다. 디코딩할 수 없는 파일도 탈락합니다. 탈락한 영상은 `keep = False`가 되어 학습, 검증, 테스트에서 제외됩니다.
- **전체 데이터셋**(최종 학습 실행, [`quality_filter_report.txt`](../results/quality_filter_report.txt)): 112,120장, **5장 제외**, 모두 대비가 낮은 영상. 너무 어둡거나, 너무 밝거나, 읽을 수 없는 영상은 없었습니다.
- **샘플**(중간 분석, `images_001`, 4,999장, 원본 1024×1024): 평균 밝기는 58부터 216까지이며, 98%가 88과 180 사이입니다. 어느 밝기 임계값에도 가까운 영상은 없습니다.
- 규칙과 임계값은 모델을 비교하기 전에 정했습니다. 테스트 결과를 보고 조정하지 마십시오.

품질 검사가 잡아내지 **못하는** 것:

- `00001085_000.png`는 `PA`로 표기되어 있지만 **측면** 영상입니다.
- 촬영 구도가 특이한 영상도 통과합니다. 샘플에서 가장 어두운 영상(μ = 58)은 넓은 검은 테두리 안의 작고 기울어진 필름이고, 다른 어두운 영상은 확대된 앙와위 이동형 촬영입니다.
- 이런 영상을 잡으려면 다른 검사(촬영 방향 또는 신체 부위 분류기, 또는 수동 검토)가 필요합니다. 프로젝트 범위에는 포함하지 않았습니다.

**두 가지 밝기 집단.** 밝기 히스토그램에는 약 110과 약 160 두 개의 봉우리가 있습니다. PA와 AP 영상이 두 봉우리에 모두 나타납니다. PA 영상이 약간 더 밝습니다(중앙값 129.6, AP는 121.5). 봉우리는 서로 다른 촬영 장비나 후처리에서 생겼을 가능성이 높지만, 조사하지는 않았습니다. CLAHE와 정규화는 이런 전역 차이를 완전히 없애지 못하므로, 모델이 전체 밝기를 지름길로 사용할 수 있습니다. Grad-CAM과 하위 집단 분석에서 이 점을 살펴야 합니다.

## 학습 증강

**그림:** `09_training_augmentation.png`.

- 증강은 캐시된 영상, 즉 CLAHE 후의 영상에 실행됩니다. 각 epoch마다 모든 학습 영상의 새로운 무작위 버전이 만들어집니다. 그림은 중간 분석의 증강으로, CLAHE 전에 실행되었고 대비나 밝기 변화가 없었습니다.
- **테두리:** 이동이나 회전 후 빈 영역은 가장자리 픽셀을 반복해 채웁니다(`padding_mode="border"`). 중간 분석 버전은 테두리를 거울 반사로 채워 케이블과 경계의 반사된 복사본이 생겼습니다.
- **좌우 반전:** 반전하면 심장이 오른쪽으로 가고 `L` 표지가 뒤집힙니다. 해부학적으로 드문 영상이 됩니다. 심비대(Cardiomegaly)처럼 좌우에 따라 달라지는 소견에 혼란을 줄 수 있습니다. 반전 없이 학습해 보면 도움이 되는지 알 수 있습니다.

## 학습, 검증, 추론의 입력이 같습니다

**그림:** `08_resize_clahe_order.png`.

| 확인 항목 | 결과 |
| --- | --- |
| 같은 영상을 두 번 처리(검증 경로) | 동일한 텐서 |
| 출력 크기, 타입, 값 | 3×224×224, `float32`, 모두 유한한 값, 예시 영상의 범위 [−2.10, 2.64] |
| API 디코딩(`PIL` `convert("L")`) 대 학습 디코딩(`cv2.IMREAD_GRAYSCALE`) | 71개의 RGBA 파일을 포함한 샘플 영상 4,999장 모두 픽셀이 동일 |
| 크기 조정 → CLAHE 대 CLAHE → 크기 조정(중간 분석에서 측정) | 영상별 평균 차이: 중앙값 5.4 그레이 레벨, 95번째 백분위수 7.1. **서로 바꿔 쓸 수 없습니다.** |
| API 전처리 대 학습 전처리 | `tests/models/test_predict_logic.py`가 독립 실행형 예측 스크립트와 `load_and_preprocess`의 픽셀이 같은지 확인 |

최종 모델은 CLAHE를 크기 조정 전에 적용해 학습했습니다. 배포 번들의 `inference_config.json`에 이 설정이 기록되어 있습니다([`tests/models/data/inference_config.json`](../../tests/models/data/inference_config.json)에 사본).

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

API는 `prepare_ensemble_image`(`src/models/inference.py`)에서 이 블록을 읽어 같은 설정을 `preprocess_tensor`에 전달합니다.

아직 확인하지 않은 것: JPEG 업로드(손실 압축 때문에 원본 PNG와 픽셀이 약간 다름)와 DICOM 입력이 점수를 얼마나 바꾸는지.

## 그림 재현

그림은 중간 분석의 파이프라인(CLAHE를 크기 조정 후에 적용)을 따릅니다. 그림은 [NIH 다운로드 페이지](https://nihcc.app.box.com/v/ChestXray-NIHCC)의 `images_001.tar.gz`(영상 4,999장, 환자 1,335명)와 `Data_Entry_2017.csv`, `BBox_List_2017.csv`로 만들었습니다. 스크립트는 Kaggle 전체 zip도 받습니다.

```bash
python scripts/make_preprocessing_figures.py --images <folder with PNGs or Kaggle zip> --metadata <Data_Entry_2017.csv> --bbox <BBox_List_2017.csv>
```

`requirements.txt`의 `opencv-python-headless`, `numpy`, `pandas`, `matplotlib`, `Pillow`가 필요하며, 영상 5,000장에 약 3분이 걸립니다. 예시 영상은 시드 42로 고릅니다.

출력은 Git이 무시하는 `outputs/preprocessing/`에 저장됩니다. **그림은 커밋하지 마십시오:** NIH 영상이 들어 있습니다.

| 파일 | 내용 |
| --- | --- |
| `01_pipeline_overview.png` | 파이프라인 다이어그램 |
| `02_pipeline_steps.png` | 각 단계 후의 영상 한 장과 히스토그램 |
| `03_clahe_before_after.png` | 소견 6개의 CLAHE 전후 |
| `04_clahe_nodule_examples.png` | 결절 영상 4장의 CLAHE 전후 |
| `05_clahe_lesion_zoom.png` | 종괴 바운딩 박스, 전체 영상과 확대, 전후 |
| `06_clahe_parameters.png` | Clip limit와 타일 크기 비교 |
| `07_intensity_histograms.png` | 평균 히스토그램과 영상별 대비, 전후 |
| `08_resize_clahe_order.png` | 크기 조정 → CLAHE 대 CLAHE → 크기 조정 |
| `09_training_augmentation.png` | 무작위 학습 증강 |
| `10_brightness_quality_check.png` | 임계값을 표시한 밝기 분포, 가장 어둡거나 밝은 영상 |
| `summary.json` | 이 문서의 모든 수치 |
| `examples_used.csv` | 각 그림에 어떤 영상이 쓰였는지 |
| `per_image_stats.csv` | 모든 영상의 밝기, 대비, 검사 결과 |

## 한계와 남은 질문

1. **CLAHE 설정은 튜닝하지 않았습니다.** fold 0에서 CLAHE를 제거해도 측정 가능한 차이가 없었지만, 다른 설정은 시험하지 않았습니다.
2. **품질 검사는 최소한의 안전장치입니다.** 잘못된 촬영 방향, 다른 신체 부위, 회전은 찾아내지 못합니다.
3. **224×224는 작은 소견에 비해 해상도가 낮습니다.** 1 cm 결절이 약 5픽셀입니다. 320×320으로 학습하면 주로 작은 소견에서 AUROC가 올랐지만, 모델당 CPU 시간이 39% 늘었습니다([실험](../model-evaluation-results.ko.md#해상도와-clahe-실험)). 배포 모델은 224×224를 유지합니다.
4. **그림은 압축 파일 하나와 중간 분석의 파이프라인에서 만들었습니다.** `images_001`은 환자 1,335명이며 결절 바운딩 박스가 없습니다. 전체 데이터셋 수치는 최종 학습 실행에서 가져왔습니다.
5. **좌우 반전**은 해부학적으로 드문 학습 영상을 만들며, 그 영향은 측정하지 않았습니다.
