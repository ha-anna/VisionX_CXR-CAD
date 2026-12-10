[English](README.md) | [한국어](README.ko.md)

# VisionX_CXR-CAD

NIH ChestX-ray14, DenseNet-121, EfficientNet-B0, Grad-CAM, FastAPI, Streamlit을 사용한 흉부 X선 영상 다중 레이블 질환 탐지 시스템입니다.

> **교육용 프로젝트이며 진단용이 아닙니다.** VisionX는 학생 캡스톤 프로토타입입니다. 점수는 방사선 판독문에서 자동으로 추출되어 오류가 포함된 NIH ChestX-ray14 레이블을 기준으로 측정되었습니다. 이 값은 임상 성능 지표가 아니며, 최종 진단은 의료 전문가가 내려야 합니다.

**체험하기:** [VisionX 대시보드](https://visionx-viewer.onrender.com/) · [API 상태 페이지](https://api.visionx.haanna.com/) · [API 문서(Swagger UI)](https://api.visionx.haanna.com/docs)

![VisionX 뷰어: 흉수에 대한 Grad-CAM 히트맵을 비교 보기로 표시한 X선 영상, 14개 소견의 점수와 기준값, 표시된 소견, PDF 보고서 버튼](docs/images/dashboard-ko.png)

PNG, JPEG 또는 DICOM 형식의 흉부 X선 영상을 업로드합니다. VisionX는 14개 소견의 점수를 계산하고, 기준값 이상인 소견을 표시하며, 각 소견의 Grad-CAM 히트맵을 보여 주고, 한국어 또는 영어 PDF 보고서를 내보냅니다. 프로젝트 요구사항이 각각 어디에서 충족되는지는 [요구사항 체크리스트](docs/requirements-checklist.ko.md)에 정리되어 있습니다.

이 문서는 [영어 README](README.md)의 번역본입니다. 영어 문서가 기준입니다. 링크된 상세 문서 중 일부는 한국어 버전이 있으며, 나머지는 영어로 제공됩니다.

## 목차

- [동작 방식](#동작-방식)
- [결과](#결과): [목표 달성](#목표-달성), [모델 비교](#모델-비교), [소견별 성능](#소견별-성능), [데이터 준비](#데이터-준비), [Focal Loss](#학습과-focal-loss), [운영점](#운영점), [확률 보정](#확률-보정), [하위 집단](#하위-집단-분석), [외부 검증](#외부-검증과-도메인-시프트), [Grad-CAM과 오류](#grad-cam과-오류-분석)
- [Docker로 실행](#docker로-실행)
- [API](#api)
- [학습과 평가 재현](#학습과-평가-재현)
- [한계와 향후 과제](#한계와-향후-과제)
- [프로젝트 구조](#프로젝트-구조)
- [개발](#개발)
- [문서](#문서)
- [팀](#팀)
- [감사의 말과 라이선스](#감사의-말과-라이선스)

## 동작 방식

```mermaid
flowchart LR
    U["브라우저"] --> D["Streamlit 대시보드<br/>(Render)"]
    D -- "HTTPS: /predict, /gradcam" --> P["Caddy<br/>(HTTPS 프록시)"]
    P --> A["FastAPI 서비스<br/>(VPS의 Docker)"]
    A --> M["앙상블<br/>DenseNet-121 5개 + EfficientNet-B0 5개"]
    H[("Hugging Face<br/>모델 번들")] -. "이미지 빌드 시 다운로드하고<br/>체크섬 검증" .-> A
```

1. **업로드:** 대시보드는 X선 영상을 API로 보냅니다. 대시보드는 모델을 직접 불러오지 않으며, 대시보드 이미지에는 PyTorch도 포함되어 있지 않습니다.
2. **전처리:** API는 PNG, JPEG 또는 DICOM을 읽습니다. DICOM은 먼저 환자 식별 정보를 제거합니다. 이후 CLAHE를 적용하고 224 × 224로 크기를 조정한 뒤 정규화합니다.
3. **점수 계산:** 10개 모델이 원본 영상과 좌우 반전 영상의 점수를 계산하고, 확률을 평균합니다(소프트 보팅). 이어서 각 소견의 점수를 소견별 온도로 확률 보정하고 소견별 기준값과 비교합니다.
4. **설명:** 선택한 소견에 대해 `/gradcam`이 DenseNet-121 5개 모델의 Grad-CAM을 평균합니다. 대시보드는 점수를 먼저 요청하고 히트맵은 나중에 요청하므로 결과가 빠르게 표시됩니다.

`main`에 병합할 때마다 GitHub Actions가 API를 배포합니다. 테스트와 타입 검사, 이미지 빌드, 새 이미지가 샘플 X선 영상의 기록된 점수를 재현하는지 확인, 상태 확인을 거치며, 실패하면 이전 버전으로 자동 롤백합니다. 자세한 내용은 [API](docs/api/README.md) 및 [대시보드](docs/dashboard/README.ko.md) 문서를 참고하십시오.

## 결과

모든 결과는 고정된 NIH ChestX-ray14 테스트셋(환자 4,621명의 영상 16,724장)에서 측정했습니다. 이 테스트셋은 학습, 조정, 확률 보정에 사용하지 않았습니다. AUROC와 AUPRC는 14개 소견의 평균입니다. 전체 표와 그림은 [모델 평가 결과](docs/model-evaluation-results.ko.md)에, 원본 파일은 [`docs/results/`](docs/results/)에 있습니다.

### 목표 달성

| 요구사항 | 목표 | 결과 | 출처 |
| --- | --- | --- | --- |
| 평균 AUROC | ≥ 0.80 | **0.8478** (앙상블) | [모델 비교](docs/model-evaluation-results.ko.md#모델-비교) |
| 확률 보정 오차(평균 ECE) | Temperature Scaling 후 ≤ 0.10 | **0.0428** (보정 전 0.0854) | [확률 보정](docs/model-evaluation-results.ko.md#확률-보정) |
| 영상 1장당 추론 시간 | ≤ 500 ms | 점수 기준 서버 중앙값 **353 ms** (p95 376 ms), HTTPS 전체 응답 중앙값 475 ms | [벤치마크](docs/performance/2026-12-05_03-03-33_43cb2c5.md) |
| 하위 집단 성능 차이(성별, 연령, 촬영 방향) | AUROC 차이 ≥ 0.10의 원인 분석 | 최대 평균 차이 0.025, 소견별 차이 4건이 10%에 도달하여 분석함 | [하위 집단](docs/model-evaluation-results.ko.md#하위-집단) |
| 외부 검증 | CheXpert 또는 PadChest | CheXpert 공통 소견 7개: 0.8536 (NIH 0.8589) | [외부 검증](docs/model-evaluation-results.ko.md#외부-검증) |

500 ms 목표는 점수 계산 기준으로 충족합니다. `/predict`는 기본적으로 Top-1 히트맵도 반환하며 이 경우 서버에서 658 ms가 걸리므로, 대시보드는 점수를 먼저 요청하고(`include_heatmap=false`) 히트맵은 따로 요청합니다. 시간은 운영 서버에 모드별로 30회 요청하여 측정했습니다.

### 모델 비교

| 모델 | TTA 미적용 | 좌우 반전 TTA 적용 |
| --- | --- | --- |
| DenseNet-121, 단일 체크포인트(5개 평균) | 0.8299 | 0.8330 |
| EfficientNet-B0, 단일 체크포인트(5개 평균) | 0.8253 | 0.8282 |
| DenseNet-121, 체크포인트 5개 평균 | 0.8446 | 0.8455 |
| EfficientNet-B0, 체크포인트 5개 평균 | 0.8411 | 0.8420 |
| **VisionX 앙상블: DenseNet-121 5개 + EfficientNet-B0 5개, 소프트 보팅** | 0.8475 | **0.8478** |

테스트셋의 평균 AUROC입니다. 앙상블은 DenseNet-121 단일 체크포인트보다 0.0148 높으며, 향상의 대부분은 5개 폴드의 평균에서 나옵니다. 좌우 반전 TTA는 단일 체크포인트에서는 약 0.003, 앙상블에서는 0.0003만 높입니다. 5-폴드 교차 검증의 검증 AUROC는 DenseNet-121이 0.8322 ± 0.0031, EfficientNet-B0이 0.8274 ± 0.0027입니다. 소견별 테스트 AUROC는 0.703(폐 침윤)부터 0.939(탈장)까지입니다.

한 폴드에서 진행한 통제 실험([노트북](notebooks/2026-12-05_resolution_clahe_experiments.ipynb))에서는 CLAHE를 제거해도 측정 가능한 차이가 없었고, 320 × 320으로 학습하면 검증 AUROC가 0.0052(95% 신뢰구간 +0.0007~+0.0103) 높아졌습니다. 향상은 주로 결절처럼 작은 소견에서 나타났으며, 모델당 CPU 시간은 39% 늘었습니다. 자세한 내용은 [실험 결과](docs/model-evaluation-results.ko.md#해상도와-clahe-실험)를 참고하십시오.

### 소견별 성능

테스트셋에서의 앙상블 성능입니다. ECE는 Temperature Scaling 후의 값입니다. 출처: [`per_class_metrics.csv`](docs/results/per_class_metrics.csv), [`calibration_per_class.csv`](docs/results/calibration_per_class.csv).

| 소견 | 테스트 양성 수 | AUROC | AUPRC | 보정 후 ECE |
| --- | --- | --- | --- | --- |
| 탈장(Hernia) | 43 | 0.939 | 0.365 | 0.002 |
| 폐기종(Emphysema) | 417 | 0.935 | 0.398 | 0.017 |
| 심비대(Cardiomegaly) | 426 | 0.921 | 0.292 | 0.039 |
| 폐부종(Edema) | 333 | 0.902 | 0.181 | 0.053 |
| 흉수(Effusion) | 1,935 | 0.890 | 0.536 | 0.107 |
| 기흉(Pneumothorax) | 810 | 0.886 | 0.347 | 0.047 |
| 종괴(Mass) | 835 | 0.857 | 0.339 | 0.037 |
| 폐섬유화(Fibrosis) | 281 | 0.833 | 0.123 | 0.011 |
| 폐 경화(Consolidation) | 692 | 0.829 | 0.174 | 0.036 |
| 흉막 비후(Pleural_Thickening) | 497 | 0.823 | 0.151 | 0.040 |
| 무기폐(Atelectasis) | 1,691 | 0.814 | 0.350 | 0.063 |
| 폐렴(Pneumonia) | 220 | 0.771 | 0.047 | 0.017 |
| 결절(Nodule) | 930 | 0.767 | 0.233 | 0.016 |
| 폐 침윤(Infiltration) | 2,941 | 0.703 | 0.337 | 0.112 |
| **평균** | | **0.848** | **0.277** | **0.043** |

AUPRC는 소견의 유병률에 따라 달라지므로, 폐렴(테스트 영상의 1.3%)처럼 드문 소견은 AUROC가 적절하더라도 AUPRC가 낮습니다. 가장 흔하면서 NIH 레이블의 잡음이 가장 큰 폐 침윤의 AUROC가 가장 낮습니다.

### 데이터 준비

- **데이터셋:** NIH ChestX-ray14, 환자 30,805명의 영상 112,120장입니다. 14개 소견은 멀티 핫 인코딩되며, "No Finding"은 14개 레이블이 모두 0인 행입니다.
- **품질 필터:** 너무 어둡거나 밝거나 대비가 낮은 영상을 제거합니다. 5장이 모두 낮은 대비로 제거되어 112,115장이 남았습니다.
- **데이터 분할:** 환자 단위로 학습 85%, 고정 테스트 15%로 나누고, 학습 데이터 안에서 5-폴드 GroupKFold를 수행합니다. [데이터 누수 검사](docs/results/leakage_check.txt)로 어떤 환자도 두 세트에 동시에 포함되지 않음을 확인했습니다.
- **전처리:** CLAHE(clip limit 2.0, 8 × 8 타일), 224 × 224 크기 조정, ImageNet 정규화를 적용합니다.
- **유병률:** 17.7%(폐 침윤)부터 0.2%(탈장)까지이며, 영상의 53.8%는 소견이 없습니다. 손실 함수는 각 소견에 음성 대 양성 비율의 제곱근만큼 가중치를 주므로, 드문 소견의 비중은 커지지만 탈장(비율 517)이 손실을 지배하지는 않습니다.

[유병률 표, 동시 발생 히트맵, CLAHE 시인성 비교](docs/model-evaluation-results.ko.md#데이터-준비)는 평가 결과 문서에 있습니다.

### 학습과 Focal Loss

DenseNet-121(ImageNet 가중치)에 14개 출력의 시그모이드 헤드를 사용하고, 클래스 가중치를 적용한 직접 구현 Focal Loss, AdamW와 Cosine Annealing, 검증 AUROC 기준 조기 종료(patience 5)로 학습했습니다. EfficientNet-B0도 같은 방식으로 학습했습니다.

| Focal Loss γ | 평균 AUROC | 평균 AUPRC | ECE | 해석 |
| --- | --- | --- | --- | --- |
| **0 (클래스 가중 BCE)** | **0.8313** | **0.2669** | **0.084** | 세 지표 모두 최고, 선택 |
| 1 | 0.8307 | 0.2666 | 0.152 | 순위 성능은 같고 확률 보정이 크게 악화 |
| 2 | 0.8249 | 0.2511 | 0.215 | 순위 성능과 확률 보정 모두 악화 |

DenseNet-121의 폴드 0 검증 결과입니다. Focal Loss는 도움이 되지 않았습니다. 클래스 가중치가 이미 불균형을 처리하고, Focal Loss가 강조하는 "어려운" 예시 중 다수가 NIH 레이블 오류이기 때문입니다. 자세한 내용은 [γ 실험](docs/model-evaluation-results.ko.md#focal-loss-γ-실험)을 참고하십시오.

### 운영점

각 소견에는 테스트셋이 아닌 OOF(out-of-fold) 예측으로 정한 기준값 세 가지가 있습니다.

| 기준 | 용도 | 평균 민감도 | 평균 특이도 | 평균 PPV | 평균 NPV |
| --- | --- | --- | --- | --- | --- |
| Youden's J | 뷰어 기본값: 균형 잡힌 판독 보조 | 0.771 | 0.777 | 0.142 | 0.979 |
| 민감도 90% | 스크리닝: 질환을 놓치는 비용이 추가 검사 비용보다 큼 | 0.917 | 0.543 | 0.098 | 0.989 |
| 특이도 90% | 확진 보조: 불필요한 검사 감소 | 0.584 | 0.903 | 0.208 | 0.971 |

스크리닝 기준에서는 기준값 미만인 영상이 평균 98.9% 음성이지만, 음성 영상의 약 절반이 표시됩니다. 확진 보조 기준에서는 PPV가 약 두 배가 되지만, 음성 결과만으로 소견을 배제해서는 안 됩니다. 드문 소견은 어떤 기준값에서도 PPV가 낮습니다. [소견별 운영점](docs/model-evaluation-results.ko.md#선별과-확인을-위한-운영점)을 참고하십시오.

### 확률 보정

OOF 예측으로 소견별로 학습한 Temperature Scaling은 평균 기대 보정 오차(ECE)를 0.0854에서 0.0428로 낮추었고, 14개 소견 모두에서 ECE가 낮아졌습니다. 최대 보정 오차는 점수가 가장 높은 소수의 구간에서 여전히 과대 추정되어 증가했습니다. [신뢰도 다이어그램](docs/results/reliability_diagram.png)을 참고하십시오.

### 하위 집단 분석

| 요인 | 집단별 평균 AUROC | 최대 차이 |
| --- | --- | --- |
| 성별 | 남성 0.8552 · 여성 0.8392 | 0.016 |
| 연령 | 0–39세 0.8529 · 40–59세 0.8405 · 60세 이상 0.8160 | 0.025 |
| 촬영 방향 | PA 0.8292 · AP 0.8271 | 0.002 |

연령과 촬영 방향의 평균은 모든 집단에 공통인 13개 소견으로, 성별의 평균은 14개 소견 모두로 계산했습니다. 평균 차이 중 AUROC 0.10에 가까운 것은 없습니다. 소견별로는 4건이 10%에 도달했으며(촬영 방향별 폐 침윤, 성별과 연령별 폐섬유화, 연령별 폐렴), 집단별 양성 영상이 적은 것이 가장 유력한 원인입니다. [하위 집단 분석](docs/model-evaluation-results.ko.md#하위-집단)을 참고하십시오.

### 외부 검증과 도메인 시프트

CheXpert 검증셋의 정면 영상 202장에서 앙상블은 공통 소견 7개에 대해 평균 AUROC 0.8536을 기록했습니다(NIH 0.8589). 평균은 거의 떨어지지 않았지만 소견별로는 양방향으로 변했고(심비대 −0.067, 폐 경화 +0.089), NIH에서 학습한 확률 보정은 이전되지 않았습니다(NIH 온도 적용 시 ECE 0.119 → 0.132). 도메인 시프트의 원인은 다음과 같습니다.

1. **병원과 장비:** NIH Clinical Center와 Stanford Hospital은 촬영 장비와 촬영 설정이 다릅니다.
2. **레이블:** NIH 레이블은 판독문에서 자동 추출되었지만, CheXpert 검증 레이블은 각각 영상의학과 전문의 3명의 다수결로 정해졌습니다([CheXpert 논문](https://arxiv.org/abs/1901.07031)).
3. **환자군:** CheXpert 영상의 환자는 훨씬 중증입니다. 심비대는 13배, 폐부종은 10배 더 흔합니다. AUROC는 유병률의 영향을 받지 않지만, 보정된 점수와 PPV는 영향을 받습니다.
4. **영상 처리:** 해상도, 파일 형식, 대비 처리가 다르지만, 224 × 224로 크기를 조정한 후에는 밝기와 대비가 거의 같습니다.

[외부 검증 결과](docs/model-evaluation-results.ko.md#외부-검증)를 참고하십시오.

### Grad-CAM과 오류 분석

히트맵은 DenseNet-121의 마지막 합성곱 특징 맵(분류기가 사용하는 1,024개 채널 전체)에서 계산한 Grad-CAM을 5개 폴드에 대해 평균한 것입니다. 원본 영상에서만 계산하므로 좌우 반전 TTA가 좌우 위치를 섞지 않습니다. 아래 오류 사례와 폐 밖 활성화 결과는 마지막 합성곱 층(1,024개 채널 중 32개)만 사용하던 이전 히트맵으로 만든 것이며, 현재 히트맵으로 다시 실행하고 있습니다(#163).

- **오류 사례:** Youden's J 기준값에서 가장 확신이 높은 위양성과 위음성 각 6건입니다.

  | 사례 | 소견 | 점수 | NIH 레이블 | 히트맵 | 해석 |
  | --- | --- | --- | --- | --- | --- |
  | FP-1, FP-2 | 탈장 | 0.99 | 결절; No Finding | 심장 뒤쪽, 한 환자의 영상 2장 | 레이블 오류 가능성: 열공 탈장이 보이는 것으로 판단됨 |
  | FP-3 | 폐기종 | 0.99 | No Finding | 오른쪽 폐와 흉벽 | 판독문 표현 문제: 흉벽의 공기(피하기종) |
  | FP-4 | 폐기종 | 0.99 | No Finding | 상부 폐, 관과 전선 위 | 중환자실 영상에서의 지름길 학습 가능성 |
  | FP-5, FP-6 | 심비대 | 1.00 | No Finding | 심장 | 레이블 오류 가능성: 심장이 커 보임 |
  | FN-1~FN-6 | 폐 침윤, 흉수, 무기폐(각 2건) | 0.0002–0.016 | 양성 | 영상 가장자리와 어깨: 0에 가까운 점수의 잡음 | 폐가 깨끗해 보임: 레이블 오류 가능성 또는 224 px에서 보기 어려운 소견 |

  ![가장 확신이 높은 위양성 6건의 Grad-CAM](docs/results/error_cases_fp.png)

- **폐 밖 활성화:** 표시된 테스트 영상 100장 중 19장의 히트맵이 자동 폐 마스크 밖에 주로 위치했습니다. 그중 12장은 상복부, 영상 가장자리, 뼈 또는 기기를 가리켜 지름길 학습(shortcut learning)을 시사하지만, 대부분 약한 표시였습니다(절반은 점수 0.05 이하). 나머지 7장은 흉막처럼 타당한 위치를 가리켰습니다.
- **폐기종**은 폐뿐 아니라 흉벽의 공기에도 반응하는 것으로 보입니다.

이 해석은 영상의학과 전문의의 판독이 아닙니다. [오류 사례](docs/model-evaluation-results.ko.md#오류-사례)와 [폐 밖 활성화](docs/model-evaluation-results.ko.md#폐-밖의-활성)를 참고하십시오. 두 분석 모두 [재실행 노트북](notebooks/2026-12-06_gradcam_rerun.ipynb)으로 다시 수행할 수 있습니다.

## Docker로 실행

API 이미지는 빌드 중에 팀의 공개 Hugging Face 저장소 [visionx-cxr-cad/visionx-ensemble](https://huggingface.co/visionx-cxr-cad/visionx-ensemble)에서 학습된 앙상블을 다운로드합니다. 계정이나 토큰은 필요하지 않습니다. Dockerfile이 배포된 릴리스(고정된 커밋과 아카이브의 SHA-256)를 지정하므로 모든 빌드가 같은 모델을 받습니다.

아래 단계는 2026년 12월 6일에 Docker Desktop이 설치된 Mac에서 마지막으로 확인했습니다. Dev Container 안이 아니라 컴퓨터의 터미널에서 실행하십시오.

1. Docker를 시작합니다. 개발 환경이 실행 중이면 포트 8000과 8501을 비우기 위해 중지합니다: `docker compose down`.

2. API와 대시보드 이미지를 빌드합니다. API 빌드는 PyTorch와 모델을 다운로드하고 아카이브의 SHA-256을 확인합니다. 첫 빌드는 몇 분이 걸리며 이미지 크기는 약 5 GB입니다.

   ```bash
   docker build --target production -t visionx-api .
   docker build -f Dockerfile.streamlit -t visionx-dashboard .
   ```

3. 두 컨테이너를 같은 네트워크에서 시작합니다. 이전 실행에서 같은 이름의 컨테이너가 남아 있으면 먼저 `docker rm -f visionx-api visionx-dashboard`로 제거합니다.

   ```bash
   docker network create visionx
   docker run -d --name visionx-api --network visionx -p 127.0.0.1:8000:8000 visionx-api
   docker run -d --name visionx-dashboard --network visionx -p 127.0.0.1:8501:8501 \
     -e API_URL=http://visionx-api:8000 visionx-dashboard \
     python -m streamlit run src/dashboard/app.py --server.address=0.0.0.0 --server.port=8501
   ```

4. API를 확인합니다. 10개 모델을 불러오고 워밍업 예측을 통과하면 `/health`가 다음과 같이 응답합니다.

   ```bash
   curl -s http://localhost:8000/health
   # {"status":"ok","model_loaded":true,"mode":"ensemble","model_version":"2026_11_23_ensemble"}
   ```

   이후 대시보드는 http://localhost:8501, Swagger UI는 http://localhost:8000/docs 에서 엽니다.

5. 명령줄에서 예측을 실행해 봅니다. 합성 DICOM 샘플의 최상위 소견은 흉수이며, 점수는 약 0.85로 기준값 0.31 이상입니다.

   ```bash
   curl -s -F "file=@samples/sample-xray.dcm" "http://localhost:8000/predict?include_heatmap=false"
   ```

6. 모두 중지합니다.

   ```bash
   docker rm -f visionx-dashboard visionx-api && docker network rm visionx
   ```

개발 시에는 `make download-models`가 같은 번들을 `models/`에 다운로드하고(토큰 불필요), `make docker-up`이 저장소를 마운트한 상태로 API와 대시보드를 시작합니다([`compose.yaml`](compose.yaml) 참고).

## API

| 메서드 | 경로 | 반환값 |
| --- | --- | --- |
| GET | `/health` | 모델 로드 여부(시작 시 워밍업 예측 실행) |
| POST | `/predict` | 14개 소견의 점수, 표시된 소견, Top-1 소견, 기준값, 그리고 기본적으로 Top-1 히트맵(Base64 PNG) |
| POST | `/gradcam` | 한 소견의 히트맵. 파일을 업로드하거나 `/predict`의 `image_id`를 사용 |
| GET | `/docs` | Pydantic 스키마로 생성된 Swagger UI |

대시보드가 API를 사용하는 방식입니다. 점수를 먼저 받고, 사용자가 선택한 소견마다 X선 영상을 다시 업로드하지 않고 히트맵을 받습니다.

```mermaid
sequenceDiagram
    participant D as 대시보드
    participant A as FastAPI
    participant M as 앙상블
    D->>A: POST /predict?include_heatmap=false (X선 영상 파일)
    A->>A: 파일 확인, PNG/JPEG/DICOM 읽기, DICOM 환자 식별 정보 제거
    A->>M: 전처리(CLAHE, 224 × 224), 모델 10개 × 영상 2개(좌우 반전 TTA)
    M-->>A: 확률 평균
    A->>A: 소견별 Temperature Scaling과 기준값 적용
    A-->>D: 점수, 표시된 소견, Top-1, 기준값, image_id
    D->>A: POST /gradcam?disease=Effusion&image_id=…
    A->>M: DenseNet-121 5개 모델의 Grad-CAM 평균
    A-->>D: 히트맵 레이어(PNG, Base64)
```

`/predict`와 `/gradcam`은 최대 10 MB의 PNG, JPEG, 비압축 DICOM을 받습니다. 잘못된 파일은 사유와 함께 400, 413 또는 415를 반환합니다. [샘플 DICOM](samples/README.md)에 대한 `/predict?include_heatmap=false` 응답을 줄인 예시입니다.

```json
{
  "schema_version": "1.0",
  "model_version": "2026_11_23_ensemble",
  "scores": { "Atelectasis": 0.396, "Effusion": 0.853, "Mass": 0.190, "Consolidation": 0.132, "Cardiomegaly": 0.002 },
  "detected_diseases": [
    { "name": "Atelectasis", "score": 0.396 },
    { "name": "Effusion", "score": 0.853 },
    { "name": "Mass", "score": 0.190 },
    { "name": "Consolidation", "score": 0.132 }
  ],
  "top1": { "name": "Effusion", "score": 0.853, "detected": true },
  "heatmap_base64": null,
  "thresholds_applied": true,
  "cutoffs": { "Atelectasis": 0.166, "Effusion": 0.315, "Mass": 0.090, "Consolidation": 0.063, "Cardiomegaly": 0.047 }
}
```

전체 응답에는 14개 소견의 점수와 기준값, `inference_time_ms`, `image_id`가 모두 포함됩니다. 소견은 점수가 해당 소견의 기준값 이상일 때 표시되므로, 낮은 점수가 표시되고(폐 경화, 0.13) 더 높은 점수가 표시되지 않을 수 있습니다. 요청은 방문자별로 속도 제한이 적용됩니다. [API 문서](docs/api/endpoints.md)를 참고하십시오.

## 학습과 평가 재현

학습과 평가 코드는 [`src/`](src/)에 있으며, [`notebooks/cxr_cad_colab.ipynb`](notebooks/cxr_cad_colab.ipynb)가 Google Colab GPU에서 전체 과정을 실행합니다. 데이터 준비, Focal Loss γ 실험, 두 아키텍처의 5-폴드 교차 검증, 고정 테스트셋 평가, Grad-CAM 분석, 외부 검증을 포함합니다. [노트북 안내서](notebooks/README.ko.md)에 다운로드할 항목, 설정할 두 경로, 각 결과에 사용되는 출력 파일이 정리되어 있습니다.

API 없이 학습 실행의 체크포인트로 영상 한 장의 점수를 계산하려면 다음을 실행합니다(`WORK_DIR`에 `ckpt/`와 `results/final_config.json`이 있어야 합니다).

```bash
python -m src.models.predict --image samples/sample-xray.dcm --work-dir <WORK_DIR> --model-version 2026_11_23_ensemble
```

## 한계와 향후 과제

**한계**

- **레이블:** 모든 지표는 판독문에서 자동 추출한 NIH 레이블을 기준으로 측정했습니다. 가장 확신이 높은 오류 중 다수가 레이블 오류로 보이므로, 이 수치는 임상 성능이 아닙니다.
- **지름길 학습 가능성:** 표시된 영상 100장 중 12장의 히트맵이 복부, 영상 가장자리, 뼈 또는 기기를 가리키며, 대부분 폐섬유화와 탈장의 약한 표시입니다.
- **매우 낮은 기준값:** 탈장의 기준값은 0.0013, 폐섬유화는 0.014이므로 0에 가까운 점수도 표시될 수 있습니다.
- **외부 검증**은 CheXpert 영상 202장으로 수행했습니다. 소견별 결과는 신뢰하기 어렵고, NIH 확률 보정은 다른 병원으로 이전되지 않습니다.
- **실험**(γ, 해상도, CLAHE)은 각각 한 폴드와 한 번의 학습으로 수행했습니다.
- **히트맵**은 DenseNet-121 5개 모델만 설명하고 EfficientNet-B0은 포함하지 않으며, 영상의학과 전문의가 아닌 학생이 검토했습니다.

**향후 과제**

- 작은 소견에 도움이 된 320 × 320으로 모든 폴드를 학습한 뒤, 온도와 기준값을 다시 맞추고 500 ms 목표를 다시 확인합니다.
- 지름길 학습을 줄이기 위해 학습 시 폐 바깥 영역을 마스킹하거나 잘라냅니다.
- 탈장과 폐섬유화의 기준값을 검토하고, 다른 병원의 영상에 사용하기 전에 확률 보정을 다시 수행합니다.
- 영상의학과 전문의가 레이블과 히트맵의 표본을 검토하도록 합니다.
- 수행하지 않은 보너스 과제: 불확실성 추정(Monte Carlo Dropout), Vision Transformer, 흉부 X선 영상이 아닌 입력의 거부.

## 프로젝트 구조

```text
src/
  config.py     학습과 평가 설정(경로는 환경 변수로 지정)
  data/         레이블 목록, NIH 메타데이터, 품질 필터, 환자 단위 데이터 분할, CLAHE 분석
  models/       아키텍처, Focal Loss, 학습, 앙상블 추론, 단독 예측
  evaluation/   지표, 운영점, 확률 보정, 하위 집단, 소견별 평가와 외부 검증
  xai/          Grad-CAM 오류 사례와 폐 밖 활성화 분석
  api/          FastAPI 추론 서비스
  dashboard/    Streamlit 대시보드
tests/          자동화된 테스트(src/ 구조와 동일)
configs/        레이블 순서, 전처리 기준, 분할 설정, 기록된 모델 점수
notebooks/      Colab 노트북: 학습과 평가 파이프라인, 해상도와 CLAHE 실험, Grad-CAM 재실행
scripts/        모델 다운로드, 벤치마크, 샘플 DICOM, 스모크 검사 스크립트
samples/        가짜 환자 정보가 담긴 합성 DICOM 샘플
deploy/         VPS용 운영 Compose 파일
docs/           프로젝트, API, 대시보드, 워크플로 문서. 평가 결과는 docs/results/
data/           로컬 데이터셋 — Git에서 제외
models/         로컬 가중치와 체크포인트 — Git에서 제외
```

데이터셋, 모델 가중치(`*.pt`, `*.pth`, `*.ckpt`, `*.onnx`), 생성된 출력물(`outputs/`, `predictions/`, `gradcam_outputs/`, `runs/`, `wandb/`)은 `.gitignore`로 제외됩니다. 환자 데이터는 절대 커밋하지 마십시오.

## 개발

### Dev Container

1. [Docker Desktop](https://www.docker.com/products/docker-desktop/)을 설치하고 실행합니다.
2. [VS Code](https://code.visualstudio.com/)와 **Dev Containers** 확장을 설치합니다.
3. 저장소를 클론하고 VS Code에서 폴더를 엽니다.

   ```bash
   git clone https://github.com/ha-anna/VisionX_CXR-CAD.git
   cd VisionX_CXR-CAD
   ```

4. `F1`을 누르고 **Dev Containers: Reopen in Container**를 선택합니다.
5. 첫 빌드가 끝날 때까지 기다립니다(몇 분 걸리며, 이후 시작은 빠릅니다). 이후 컨테이너에서 Python과 모든 의존성을 사용할 수 있습니다.

작업 폴더는 `/workspace`에 연결되므로 변경 내용은 내 컴퓨터에 저장되며, 8000번(API)과 8501번(대시보드) 포트가 전달됩니다. 설정이 제대로 되었는지 `make check`로 확인합니다. `requirements.txt`를 바꾼 뒤에는 `make install`을 실행하거나 컨테이너를 다시 빌드합니다(`F1` → **Dev Containers: Rebuild Container**).

Docker 없이 사용하려면 Python 3.11에서 `python -m venv .venv`로 가상 환경을 만들고 활성화한 뒤 `make install`을 실행합니다.

### 모델과 데이터

학습된 모델과 데이터셋은 Git에 포함되어 있지 않습니다.

| 항목 | 위치 | 받는 방법 |
| --- | --- | --- |
| 학습된 앙상블 | `models/2026_11_23_ensemble/` | `make download-models`(토큰 불필요) 후 `.env`에 `MODEL_BUNDLE_DIR=models/2026_11_23_ensemble` 설정([`.env.example`](.env.example) 복사) |
| NIH ChestX-ray14 영상과 라벨(학습과 평가에만 필요) | `data/` | 직접 내려받습니다. [NIH ChestX-ray14](docs/dataset/nih-chestxray14.md) 참고 |

그다음 두 터미널에서 `make api`와 `make dashboard`를 실행하고 http://localhost:8501 을 엽니다.

### 명령어

Dev Container 안의 저장소 루트에서 실행합니다.

| 명령어 | 용도 |
| --- | --- |
| `make help` | 명령어 도움말 표시 |
| `make install` | `requirements.txt`의 의존성 설치 |
| `make download-models` | Hugging Face에서 운영 모델 번들을 `models/`로 다운로드(기본값은 배포된 릴리스이며, `.env`의 값이 있으면 그 값을 사용) |
| `make sample-dicom` | PNG 샘플로 합성 DICOM 샘플 `samples/sample-xray.dcm`을 다시 생성 |
| `make lint` | Python 린트 규칙 검사 |
| `make lint-fix` | 지원되는 린트 문제 자동 수정 |
| `make format` | Python 파일 포맷팅 |
| `make format-check` | 파일을 바꾸지 않고 포맷팅 검사 |
| `make typecheck` | `src/`의 타입 검사 |
| `make test` | `tests/`의 테스트 실행 |
| `make check` | 린트, 포맷팅 확인, 타입 검사, 테스트 실행 |
| `make dashboard` | Streamlit 대시보드를 포트 `8501`에서 로컬로 시작 |
| `make api` | FastAPI를 포트 `8000`에서 자동 재시작 모드로 로컬 시작 |
| `make docker-build` | Docker Compose 서비스 이미지 빌드 |
| `make docker-up` | 이미지를 빌드하고 Docker Compose 서비스를 백그라운드에서 시작 |
| `make docker-down` | Docker Compose 컨테이너와 네트워크 중지 및 제거 |
| `make docker-logs` | Docker Compose 서비스 로그 확인 |
| `make benchmark-api` | API 응답 시간을 측정하고 Markdown 보고서 생성(`API_URL`, `BENCHMARK_COMMIT` 필요) |

프로젝트 루트에서 실행하십시오. Docker 명령어는 Docker가 실행 중이어야 합니다(예: macOS의 Docker Desktop). 로그 확인을 멈추려면 `Ctrl+C`를 누르며, 서비스는 계속 실행됩니다.

Ruff와 mypy는 `pyproject.toml`의 설정을 사용합니다. `make check`는 첫 실패에서 멈추며 파일을 수정하지 않습니다.

의존성은 컨테이너 빌드 중에 설치되므로, `make install`은 보통 `requirements.txt`를 바꾼 후에만 필요합니다.

### 설정

설정값은 코드와 분리되어 있습니다. 배포 값과 비밀 정보는 `.env`(템플릿: [`.env.example`](.env.example)), API 제한은 [`src/api/config.py`](src/api/config.py), 대시보드 설정은 [`src/dashboard/settings.py`](src/dashboard/settings.py), 학습과 평가 설정은 [`src/config.py`](src/config.py)에 있으며, 학습 경로는 환경 변수로 지정할 수 있습니다. 모델 번들은 전처리, 온도, 기준값을 `inference_config.json`에 함께 담고 있습니다. [API 설정](docs/api/configuration.md)과 [대시보드 설정](docs/dashboard/configuration.ko.md)을 참고하십시오.

### 테스트

200개가 넘는 pytest 테스트가 전처리, 멀티 핫 레이블 인코딩, API 응답 스키마와 오류, DICOM 처리, 앙상블 확률 보정과 기준값, 속도 제한, 대시보드의 API 클라이언트를 검사합니다. 모든 풀 리퀘스트(PR)에서 Ruff, mypy와 함께 지속적 통합(CI)으로 실행되며, 배포할 때마다 실제 모델이 샘플 X선 영상의 기록된 점수를 재현하는지도 확인합니다.

### API 성능 벤치마크

`make benchmark-api`는 배포된 API를 Top-1 히트맵 포함과 미포함의 두 모드로 측정하고, 날짜가 붙은 보고서를 [`docs/performance/`](docs/performance/)에 저장합니다. `API_URL`과 `BENCHMARK_COMMIT`이 필요하며, 옵션과 시간 해석 방법은 [벤치마크 안내서](docs/performance/README.ko.md)를 참고하십시오.

## 문서

| 안내서 | 내용 |
| --- | --- |
| [문서 목차](docs/README.md) | 프로젝트 안내서 개요 |
| [요구사항 체크리스트](docs/requirements-checklist.ko.md) | 프로젝트 요구사항별 충족 위치 |
| [모델 평가 결과](docs/model-evaluation-results.ko.md) | 배포 모델의 전체 평가 표와 그림 |
| [API](docs/api/README.md) | 아키텍처, 엔드포인트, 모델 관리, 설정, 보안, 운영 |
| [Streamlit 대시보드](docs/dashboard/README.ko.md) | 아키텍처, 사용자 워크플로, 로컬 개발, 설정, 문제 해결 |
| [배포 개요](docs/deployment.md) | API와 대시보드의 호스팅과 배포 |
| [데이터셋](docs/dataset/nih-chestxray14.ko.md) | NIH ChestX-ray14 데이터셋 문서 |
| [GitHub 워크플로](docs/github-workflow/README.md) | 기여와 협업 규칙 |
| [성능 벤치마크](docs/performance/README.ko.md) | 벤치마크 실행, 시간 해석, 배포 간 비교 |

### 배포

VisionX는 대시보드와 추론 API를 따로 배포합니다.

- **Render의 Streamlit 대시보드:** [대시보드 배포 안내서](docs/dashboard/deployment.ko.md)
- **VPS의 FastAPI 추론 서비스:** [API 배포 안내서](docs/api/deployment.md)
- **Hugging Face의 모델 번들:** [모델 관리 안내서](docs/api/model-management.md)

대시보드는 `API_URL` 환경 변수로 API에 연결합니다. 배포 순서와 확인 방법은 [배포 개요](docs/deployment.md)를 참고하십시오.

API를 로컬에서 실행하려면 호환되는 모델 번들이 필요합니다. 기존 API에 연결해 대시보드를 개발하려면 `make dashboard`를 실행하기 전에 `API_URL`을 설정합니다. 두 서비스를 모두 로컬에서 실행하려면 [Docker로 실행](#docker로-실행)을 참고하십시오.

### 기여

작업을 시작하기 전에 커밋 스타일, 작업 생성, 브랜치 이름, 풀 리퀘스트(PR), 리뷰, 충돌 해결에 관한 [GitHub 워크플로 안내서](docs/github-workflow/README.md)를 읽으십시오. 푸시하기 전에 `make check`를 실행하십시오. CI는 모든 풀 리퀘스트에서 같은 검사를 실행합니다.

## 팀

서강대학교 컴퓨터공학과 학생들로 구성된 팀이며, 2026-2학기 캡스톤 디자인 과목의 일환으로 이 프로젝트를 진행합니다.

**트랙:** AI 헬스케어  
**프로젝트:** 흉부 X-ray 다중 질환 탐지 시스템 (CXR-CAD) 개발  
**영문 제목:** Chest X-ray Multi-Disease Detection System (CXR-CAD)

### 팀원과 기여

<!-- TODO: 각 팀원이 자신의 항목을 확인하거나 수정한 뒤 제출합니다. 영어 README와 함께 수정하십시오. -->

| 팀원 | GitHub | 기여 |
| --- | --- | --- |
| Ha Anna Maria (팀 리더) | [ha-anna](https://github.com/ha-anna) | 프로덕트 오너 및 프로젝트 관리: 작업 계획과 정리, 풀 리퀘스트 리뷰; 프로젝트 구성과 GitHub 워크플로; Dev Container와 Docker; FastAPI 서비스와 앙상블 추론; Streamlit 대시보드와 뷰어 재설계; 소견별 Grad-CAM; Render와 Hostinger VPS 배포(HTTPS, CI/CD); 보안 강화, 성능 개선과 벤치마크; API와 대시보드 문서 |
| Maksutova Aibike | [bimoonity](https://github.com/bimoonity) | NIH ChestX-ray14 데이터셋 조사와 문서화; 영상 전처리 안내서와 그림; 대시보드 재설계와 문서화; 발표 준비 |
| Zaripov Damir | [dkapro](https://github.com/dkapro) | 프로젝트 의존성과 첫 Dockerfile; 데이터 전처리; Colab에서의 모델 학습; 모델 테스트와 평가; 저장소의 데이터 준비, 학습, 평가, Grad-CAM 분석, 예측 파이프라인; 재현 가능한 평가 파이프라인 조사 |
| Mukhiddinova Malika | [likamuradovna](https://github.com/likamuradovna) | 업로드 검사를 포함한 첫 `/health`, `/predict` 엔드포인트; 캡스톤 요구사항 점검; 대시보드 문서의 한국어 번역; 발표 준비와 발표 |
| Sadullaeva Madina | [madina1727](https://github.com/madina1727) | 저장소 구조; 전처리, 레이블 인코딩, API 스키마에 대한 pytest 테스트; API 오류 테스트와 실제 모델 검사; PDF 보고서, DICOM 업로드, 뷰어 확대·축소 기능; README의 Docker 안내; 발표 준비; 회의록 작성 |

## 감사의 말과 라이선스

- **NIH ChestX-ray14:** X. Wang, Y. Peng, L. Lu, Z. Lu, M. Bagheri and R. M. Summers, "ChestX-ray8: Hospital-scale Chest X-ray Database and Benchmarks on Weakly-Supervised Classification and Localization of Common Thorax Diseases", CVPR 2017. NIH Clinical Center의 영상과 레이블입니다.
- **CheXpert:** J. Irvin et al., "CheXpert: A Large Chest Radiograph Dataset with Uncertainty Labels and Expert Comparison", AAAI 2019. 외부 검증에만 사용했습니다.
- **폐 분할**(Grad-CAM 분석): [TorchXRayVision](https://github.com/mlmed/torchxrayvision).
- **사전 학습 가중치:** torchvision의 DenseNet-121, EfficientNet-B0 ImageNet 가중치.

코드는 [MIT 라이선스](LICENSE)로 공개됩니다. 데이터셋은 각자의 이용 약관을 따르며 이 저장소에 포함되어 있지 않습니다. 이 저장소에 있는 X선 영상은 대시보드의 샘플 영상(가짜 환자 정보가 담긴 DICOM 사본 포함)과 `docs/results/`, `docs/images/`의 그림뿐입니다.
