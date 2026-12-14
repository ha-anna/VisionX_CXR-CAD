[English](README.md) | [한국어](README.ko.md)

# 노트북

## `2026-12-05_resolution_clahe_experiments.ipynb`: 해상도와 CLAHE 실험

DenseNet-121을 fold 0에서 세 번 다시 학습하는 독립 실행형 Colab 노트북입니다(A100에서 약 2.5–3.5시간). 배포 설정(224 × 224, CLAHE), CLAHE 없음, 320 × 320 세 가지입니다. Kaggle에서 NIH ChestX-ray14를 내려받고(토큰은 Colab 시크릿 `KAGGLE_API_TOKEN`), 같은 데이터 분할을 다시 만들며, `cxr_cad_colab.ipynb`의 학습 모듈을 그대로 복사합니다. 비교, bootstrap, 지연 시간 측정을 위한 `experiments.py`만 추가했습니다. 결과는 Google Drive의 `cxr_cad_experiments/2026-12-05/`에 저장되며 [해상도와 CLAHE 실험](../docs/model-evaluation-results.ko.md#해상도와-clahe-실험)에 요약되어 있습니다. 결과가 담겨 있으므로 노트북 출력은 남겨 두었으며, X선 영상이나 환자 정보는 들어 있지 않습니다.

## `2026-12-06_gradcam_rerun.ipynb`: 배포된 히트맵으로 Grad-CAM 분석

API가 보여 주는 히트맵(DenseNet-121 fold 5개의 마지막 합성곱 특징 맵에서 Grad-CAM을 구해 평균한 것)으로 오류 사례 분석과 폐 밖 활성 분석을 다시 실행합니다. 이 저장소의 `src/xai/gradcam.py`를 사용합니다. 학습이나 예측은 하지 않습니다. Google Drive의 `WORK_DIR`에서 원래 실행의 메타데이터, 영상 캐시, 체크포인트, 저장된 테스트 예측을 읽고, 그곳의 새 `reports_gradcam_5fold` 폴더에 씁니다. GPU 런타임이 필요하며 약 15–30분이 걸립니다. 저장소가 비공개라면 GitHub 토큰을 Colab 시크릿 `GITHUB_TOKEN`으로 추가하십시오.

## `2026-12-06_gradcam_localization.ipynb`: NIH 박스로 본 Grad-CAM 위치 정확도

대시보드 히트맵이 소견 위치를 얼마나 잘 가리키는지 측정합니다(이슈 #153). 테스트 세트 영상에 있는 NIH 박스(영상의학과 전문의가 그림)를 사용하여 포인팅 게임(가장 뜨거운 픽셀이 박스 안에 있는지), 박스 안 히트맵 에너지 비율, IoU를 구합니다. API 히트맵(#166 이후 DenseNet-121의 전체 마지막 특징 맵에서 구한 Grad-CAM)을 #166 이전 히트맵(마지막 합성곱 층만 사용) 및 다섯 가지 변형(flip TTA, Grad-CAM++, 14 × 14인 세 번째 dense block, 앙상블 모델 10개 전체, fold 1개)과 비교합니다. `current` 변형이 API 히트맵과 같은지 확인하고, 저장소는 #166을 병합한 커밋에 고정합니다. 표시된 소견과 기준값 미만 소견도 비교하고, 변형마다 CPU 시간을 잽니다. 실행 전에 노트북에 적어 둔 결정 규칙이 어떤 변형이 API 히트맵을 대체할 수 있는지 정합니다. 학습은 하지 않습니다. 배포된 앙상블을 고정된 릴리스로 Hugging Face에서 내려받고 SHA-256으로 확인합니다. 분할은 Google Drive의 2026-12-05 실험 폴더에서 가져옵니다. 224 × 224 영상은 그 실행의 영상 캐시가 Drive에 있으면 그것을 쓰고, 없으면 Kaggle에서 NIH zip을 내려받아 박스가 있는 테스트 영상만 같은 단계로 만듭니다. `BBox_List_2017.csv`도 Kaggle에서 받습니다(Colab 시크릿 `KAGGLE_API_TOKEN`). GPU 런타임이면 어느 것이든 되며, 약 10–20분에 Kaggle 다운로드 약 10분이 더 걸립니다. 결과는 Drive의 `cxr_cad_experiments/2026-12-06-gradcam/`에 저장되며, [Grad-CAM 위치 정확도 보고서](../docs/results/gradcam_localization_results.md)(영어)에 정리되어 있습니다. 2026-12-09 실행의 출력은 노트북에 남겨 두었고, NIH 영상이 들어 있는 예시 그림만 뺐습니다.

## `cxr_cad_colab.ipynb`: 학습과 평가 파이프라인

이 노트북은 Google Colab에서 VisionX 모델을 학습하고 평가합니다. [README 결과](../README.ko.md#결과)의 그림과 표를 만듭니다.

### 시작하기 전에

- Colab **GPU 런타임**(A100, L4 또는 T4). 전체 실행은 두 구조마다 fold 5개와 γ 실험을 학습하므로 여러 시간이 걸립니다. 모든 단계는 다시 시작할 수 있으며, 런타임을 재시작하면 끝난 캐시와 fold는 건너뜁니다.
- Google Drive에 zip으로 저장된 **NIH ChestX-ray14**. Drive에서 PNG 112,120장을 직접 읽으면 느리므로 먼저 Colab 디스크에 압축을 푸십시오. 예: `!unzip -q /content/drive/MyDrive/nih.zip -d /content/nih`. 코드는 그 폴더 아래 어디에 있든 `Data_Entry_2017.csv`와 영상을 찾습니다.
- 외부 검증용 **CheXpert-v1.0-small**(또는 PadChest), `/content/chexpert`에 압축 해제.

### 실행

1. Colab에서 노트북을 열고 Google Drive를 마운트합니다(첫 번째 셀).
2. 1절에서 두 경로를 지정합니다.
   - `NIH_ROOT`: 압축을 푼 데이터셋, 예: `/content/nih`.
   - `WORK_DIR`: 체크포인트, 예측, 보고서를 저장할 Drive 폴더, 예: `/content/drive/MyDrive/cxr_cad`.
3. 셀을 위에서 아래로 실행합니다. 순서는 데이터 준비, CLAHE 분석, γ 실험, DenseNet-121과 EfficientNet-B0의 5-fold 교차 검증, 고정 테스트셋 평가, 소견별 표, Grad-CAM 분석, 외부 검증입니다.
4. 마지막 셀이 `reports/`와 `results/`를 zip으로 묶어 Google Drive에 저장합니다.

배치 크기, epoch, patience, 품질 필터 기준, CLAHE 파라미터 같은 설정은 [`src/config.py`](../src/config.py)에 있으며, 모든 경로는 환경 변수(`NIH_ROOT`, `WORK_DIR`)로도 지정할 수 있습니다.

### 각 결과의 출처

| `WORK_DIR`의 출력 | README 절 |
| --- | --- |
| `reports/quality_filter_report.txt`, `leakage_check.txt`, `prevalence_table.csv`, `cooccurrence_heatmap.png` | [데이터 준비](../README.ko.md#데이터-준비) |
| `reports/clahe_summary.csv`, `clahe_examples.png` | [데이터 준비](../README.ko.md#데이터-준비) |
| `reports/gamma_experiment.csv`, `best_gamma.json` | [학습과 Focal Loss](../README.ko.md#학습과-focal-loss) |
| `reports/cv_<architecture>_g<γ>.csv` | [모델 비교](../README.ko.md#모델-비교)(fold) |
| `results/model_comparison.csv` | [모델 비교](../README.ko.md#모델-비교)(단일 모델 대 앙상블, TTA) |
| `results/per_class_metrics.csv`, `section_2_3_per_finding.md` | [모델 비교](../README.ko.md#모델-비교)(소견별) |
| `results/operating_points.csv`, `operating_points_mean.csv` | [운영점](../README.ko.md#운영점) |
| `results/calibration_summary.csv`, `reliability_diagram.png` | [확률 보정](../README.ko.md#확률-보정) |
| `results/subgroup_summary.csv`, `subgroup_per_class_*.csv` | [하위 집단](../README.ko.md#하위-집단-분석) |
| `results/external_validation_chexpert.csv`, `domain_shift_stats_chexpert.csv` | [외부 검증](../README.ko.md#외부-검증과-도메인-시프트) |
| `reports/error_cases_fp.*`, `error_cases_fn.*`, `outside_lung_analysis.csv`, `outside_lung_cases.png` | [Grad-CAM과 오류 분석](../README.ko.md#grad-cam과-오류-분석) |
| `results/final_config.json` | 온도와 기준값. API가 불러오는 모델 번들에 포함됩니다. |

CheXpert 셀은 기본적으로 정면 영상 202장이 있는 `valid.csv`를 읽습니다. 더 큰 외부 테스트를 하려면 `train.csv`를 지정하십시오. 그러면 5,000장을 표본으로 뽑습니다.

### 참고

- 노트북 2절은 `src/`의 모듈 사본을 `%%writefile`로 `/content/src`에 쓰므로 Colab에서 저장소를 클론할 필요가 없습니다. `src/`의 모듈을 바꾸면 해당 셀도 함께 고치십시오. 그렇지 않으면 노트북은 이전 코드를 실행합니다.
- 각 γ 값에 대한 해석, 오류 사례의 원인, 폐 밖 히트맵의 분류 같은 일부 결과 열은 사람이 채우도록 비워 둡니다.
- 커밋하기 전에 모든 출력을 지워서 흉부 X선 영상이나 환자 정보가 Git에 들어가지 않게 하십시오.
