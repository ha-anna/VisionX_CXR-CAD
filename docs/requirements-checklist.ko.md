[English](requirements-checklist.md) | [한국어](requirements-checklist.ko.md)

# 요구사항 체크리스트

이 문서는 프로젝트 과제 명세(36_흉부 X-ray 다중 질환 탐지 시스템)의 각 요구사항이 어디에서 충족되는지 정리합니다. 결과 요약은 [README](../README.ko.md#결과)에, 전체 표는 [모델 평가 결과](model-evaluation-results.md)(영문)에 있습니다.

이 문서는 Malika가 12월 4일에 작성한 [요구사항 점검](requirements-audit.md)(영문)을 바탕으로 합니다. 점검 항목 ID(A1–E6)는 각 섹션 제목 아래에 적혀 있으며, [12월 4일 점검 이후 진행 상황](#12월-4일-점검-이후-진행-상황)에서 항목별 변경 사항과 남은 작업을 확인할 수 있습니다.

상태:

- **충족:** 완료되었으며, 근거가 저장소나 README에 있습니다.
- **결과 대기:** 코드는 있으나, 수치나 그림을 평가 실행으로 만들어 README에 추가해야 합니다.
- **일부 충족:** 일부만 완료되었으며, 비고에 빠진 부분을 적었습니다.

## 1. 데이터 전처리

점검 항목: A1–A7

| 요구사항 | 상태 | 위치 |
| --- | --- | --- |
| NIH ChestX-ray14(112,120장) 로드 | 충족 | [`src/data/dataset.py`](../src/data/dataset.py) `build_metadata` |
| pydicom으로 DICOM 메타데이터와 픽셀 파싱, 개인식별정보(PHI) 제거 및 비저장 | 충족 | [`src/api/dicom.py`](../src/api/dicom.py), 가상의 환자 정보가 들어 있는 [샘플](../samples/README.md) |
| 14개 소견의 Multi-hot Encoding, "No Finding" 별도 처리 | 충족 | [`src/data/labels.py`](../src/data/labels.py), [`src/data/dataset.py`](../src/data/dataset.py)의 `build_metadata`에서 사용; [`tests/data/test_labels.py`](../tests/data/test_labels.py), [`tests/data/test_metadata.py`](../tests/data/test_metadata.py) |
| 224 × 224 리사이즈와 ImageNet 정규화 | 충족 | [`src/models/inference.py`](../src/models/inference.py), [`src/models/architectures.py`](../src/models/architectures.py), [골든 테스트](../tests/models/test_preprocessing.py) |
| CLAHE 적용과 전후 시인성 분석 | 충족 | [CLAHE 시인성](model-evaluation-results.md#clahe-visibility), 코드: [`src/data/dataset.py`](../src/data/dataset.py)의 `clahe_visibility_analysis` |
| 너무 밝거나 어두운 영상 필터링과 개수 기록 | 충족 | [`src/data/dataset.py`](../src/data/dataset.py)의 `apply_quality_filter`, [`quality_filter_report.txt`](results/quality_filter_report.txt): 112,120장 중 5장 제거, 모두 낮은 대비 |
| 환자 단위 85:15 Train/Test 분할, Train 내부 5-Fold GroupKFold, Test는 1회 평가 | 충족 | [`src/data/dataset.py`](../src/data/dataset.py)의 `make_splits` |
| 같은 환자가 두 세트에 없음을 검증하고 문서화 | 충족 | [`leakage_check.txt`](results/leakage_check.txt): Train과 Test 사이, 각 폴드 사이에 겹침 없음. [`src/data/dataset.py`](../src/data/dataset.py)의 `leakage_check`는 겹침이 있으면 실행을 중단 |
| 유병률 표 | 충족 | [유병률과 클래스 가중치](model-evaluation-results.md#prevalence-and-class-weights) |
| 동시 발생 히트맵 | 충족 | [동시 발생](model-evaluation-results.md#co-occurrence) |

## 2. 모델 학습

점검 항목: B1, B3

| 요구사항 | 상태 | 위치 |
| --- | --- | --- |
| DenseNet-121(ImageNet) 베이스라인, 14개 Sigmoid 출력 | 충족 | [`src/models/architectures.py`](../src/models/architectures.py) |
| Focal Loss 직접 구현 | 충족 | [`src/models/losses.py`](../src/models/losses.py) |
| γ = 0, 1, 2 실험 표와 선택 근거 | 충족 | [Focal Loss γ 실험](model-evaluation-results.md#focal-loss-γ-experiment) |
| 유병률 기반 pos_weight | 충족 | [`src/models/losses.py`](../src/models/losses.py)의 `compute_pos_weight` |
| AdamW와 Cosine Annealing | 충족 | [`src/models/train.py`](../src/models/train.py) |
| 환자 단위 5-Fold 교차 검증 | 충족 | [`src/models/train.py`](../src/models/train.py)의 `run_cv` |
| Early Stopping(patience 5, 검증 AUROC) | 충족 | [`src/models/train.py`](../src/models/train.py)의 `train_fold`, [`src/config.py`](../src/config.py) |
| 폴드별 결과와 Mean ± Std | 충족 | [교차 검증](model-evaluation-results.md#cross-validation): DenseNet-121 0.8322 ± 0.0031, EfficientNet-B0 0.8274 ± 0.0027 |

## 3. TTA와 앙상블

점검 항목: B2, B4

| 요구사항 | 상태 | 위치 |
| --- | --- | --- |
| 추론 시 Horizontal Flip TTA | 충족 | [`src/models/inference.py`](../src/models/inference.py) |
| 좌우 위치에 의존하는 소견의 Grad-CAM에 대한 TTA 제한 사항 문서화 | 충족 | [README](../README.ko.md#grad-cam과-오류-분석): 히트맵은 원본 영상만 사용 |
| TTA 적용 전후 Mean AUROC | 충족 | [모델 비교](model-evaluation-results.md#model-comparison): 앙상블 +0.0003, 단일 체크포인트 약 +0.003 |
| EfficientNet-B0 추가 학습 | 충족 | [`src/models/architectures.py`](../src/models/architectures.py), 배포 번들에 5개 폴드 포함 |
| Soft Voting 앙상블 | 충족 | [`src/models/inference.py`](../src/models/inference.py) |
| 단일 모델 대비 향상 폭 | 충족 | [README](../README.ko.md#모델-비교): 0.8330 → 0.8478 |

## 4. 성능 평가

점검 항목: B5, B6, C1–C3

| 요구사항 | 상태 | 위치 |
| --- | --- | --- |
| 소견별 AUROC와 AUPRC(각 14개) | 충족 | [소견별 앙상블 결과](model-evaluation-results.md#ensemble-results-per-finding) |
| Mean AUROC 0.80 이상 | 충족 | 0.8478([README](../README.ko.md#목표-달성)) |
| 소견별 Youden's J 기준값 | 충족 | 모델 번들에 포함, API가 적용하고 뷰어에 표시 |
| 민감도 90%에서의 특이도, 특이도 90%에서의 민감도 | 충족 | [운영점](model-evaluation-results.md#operating-points-for-screening-and-confirmation) |
| 스크리닝 vs 확진 용도의 운영점 | 충족 | [운영점](model-evaluation-results.md#operating-points-for-screening-and-confirmation), [README](../README.ko.md#운영점); 뷰어와 `/predict`(`operating_point`)에서 선택 가능 |
| Reliability Diagram | 충족 | [확률 보정](model-evaluation-results.md#calibration) |
| ECE 0.10 이하, Temperature Scaling 전후 비교 | 충족 | 0.0854 → 0.0428([README](../README.ko.md#확률-보정)) |
| 성별, 연령대(0–40, 40–60, 60+), 촬영 방향(PA/AP)별 Mean AUROC | 충족 | [하위 집단](model-evaluation-results.md#subgroups), 사용 가능한 전체 소견과 공통 13개 소견 기준 |
| 하위 집단 간 0.10 AUROC 이상 차이의 원인 분석 | 충족 | 평균 차이는 0.10에 미치지 않음. 10% 이상인 단일 소견 차이 4건은 [10% 이상 차이 나는 소견](model-evaluation-results.md#findings-with-a-gap-of-10-or-more)에서 분석 |
| 외부 데이터셋(CheXpert 또는 PadChest) | 충족 | [`src/evaluation/external.py`](../src/evaluation/external.py), CheXpert 영상 202장 |
| 내부 vs 외부 성능 하락 폭 | 충족 | 7개 소견 기준 0.8589 → 0.8536([README](../README.ko.md#외부-검증과-도메인-시프트)) |
| 도메인 시프트 원인 3가지 이상 | 충족 | [README](../README.ko.md#외부-검증과-도메인-시프트) |

## 5. 설명 가능 AI와 오류 분석

점검 항목: C4, D2

| 요구사항 | 상태 | 위치 |
| --- | --- | --- |
| 마지막 합성곱 레이어 대상 Grad-CAM | 충족 | [`src/models/inference.py`](../src/models/inference.py): 분류기가 사용하는 마지막 합성곱 특징 맵의 1,024개 채널 전체(#163) |
| 양성 소견의 히트맵 | 충족 | 뷰어: 선택한 모든 소견의 히트맵, Top-1 히트맵을 먼저 불러옴 |
| 원본 영상 위 오버레이 | 충족 | 뷰어와 PDF 보고서 |
| 폐 영역을 벗어난 활성화 사례 5건 이상 | 충족 | API 히트맵으로 100건 중 19건, 각각 분류: [폐 밖 활성화](model-evaluation-results.md#activation-outside-the-lungs) |
| 지름길 학습(뼈, 의료기기, 텍스트) | 충족 | 19건 중 12건이 복부, 영상 가장자리, 뼈, 의료기기를 가리키며 대부분 약한 표시: [모델이 지름길을 쓰는가?](model-evaluation-results.md#is-the-model-using-shortcuts) |
| False Positive 5건 이상과 Grad-CAM | 충족 | 히트맵과 판독을 포함한 6건: [오류 사례](model-evaluation-results.md#error-cases) |
| False Negative 5건 이상과 Grad-CAM | 충족 | 6건, 같은 섹션 |
| 모델 오류 vs 라벨 오류, 공통 패턴과 개선 방향 | 충족 | [패턴과 개선 방향](model-evaluation-results.md#patterns-and-improvements), 판독은 영상의학과 전문의의 판독이 아님 |

## 6. 모델 서빙 API

점검 항목: D1, D3, D7

| 요구사항 | 상태 | 위치 |
| --- | --- | --- |
| FastAPI 서버 | 충족 | [`src/api/main.py`](../src/api/main.py) |
| 서버 상태와 모델 상태를 반환하는 `GET /health` | 충족 | [엔드포인트](api/endpoints.md) |
| PNG/JPEG 업로드를 받는 `POST /predict` | 충족 | DICOM도 지원 |
| 14개 확률, 탐지된 소견, Base64 Top-1 Grad-CAM | 충족 | [`src/api/schemas.py`](../src/api/schemas.py) |
| Pydantic 스키마 | 충족 | [`src/api/schemas.py`](../src/api/schemas.py), [계약 테스트](../tests/api/test_contract.py) |
| 영상 1장당 500 ms 이내 | 일부 충족 | 점수만: 서버 중앙값 353 ms. `/predict`가 기본으로 반환하는 Top-1 히트맵을 포함하면 658 ms(p95 694 ms)로 500 ms를 넘습니다. 대시보드는 점수를 먼저 요청하고 히트맵은 따로 요청합니다([벤치마크](performance/2026-12-05_03-03-33_43cb2c5.md)) |
| `/docs`의 Swagger UI | 충족 | [실제 서비스](https://api.visionx.haanna.com/docs) |
| 잘못된 형식에 대한 오류 메시지 | 충족 | [`tests/api/test_errors.py`](../tests/api/test_errors.py) |

## 7. 대시보드

점검 항목: D4, D6

| 요구사항 | 상태 | 위치 |
| --- | --- | --- |
| Streamlit | 충족 | [`src/dashboard/`](../src/dashboard/) |
| PNG와 JPEG 업로드 | 충족 | DICOM도 지원 |
| 원본 영상과 Grad-CAM 오버레이 | 충족 | 원본, Grad-CAM, 분할 보기 |
| 14개 확률의 수평 막대 그래프 | 충족 | 소견 목록 |
| 색상: 빨강 0.5 이상, 노랑 0.3–0.5, 초록 0.3 미만 | 충족 | [`viewer.js`](../src/dashboard/components/viewer/viewer.js) |
| 탐지된 소견 하이라이트 | 충족 | 표시된 소견 패널 |
| 대시보드에서 모델을 로드하지 않고 API와 HTTP로만 통신 | 충족 | [`src/dashboard/services/api_client.py`](../src/dashboard/services/api_client.py), 대시보드 이미지에는 PyTorch가 없음 |

## 8. 개발 환경과 산출물

점검 항목: D5, E1–E4

| 요구사항 | 상태 | 위치 |
| --- | --- | --- |
| API용 Dockerfile | 충족 | [`Dockerfile`](../Dockerfile) |
| `docker build`와 `docker run`으로 실행 | 충족 | [README](../README.ko.md#docker로-실행), 모델은 공개 Hugging Face 저장소에서 다운로드하며 토큰이 필요 없음 |
| pytest 테스트 3개 이상: 전처리, Multi-hot Encoding, API 스키마 | 충족 | [`tests/`](../tests/), 모든 PR에서 CI로 실행 |
| README: 실행 방법 | 충족 | [Docker로 실행](../README.ko.md#docker로-실행) |
| README: 성능 표(AUROC, AUPRC, ECE) | 충족 | [목표 달성](../README.ko.md#목표-달성), [모델 비교](../README.ko.md#모델-비교) |
| README: γ 실험 결과 | 충족 | [학습과 Focal Loss](../README.ko.md#학습과-focal-loss) |
| README: 운영점 | 충족 | [운영점](../README.ko.md#운영점) |
| README: 하위 집단과 원인 분석 | 충족 | [하위 집단 분석](../README.ko.md#하위-집단-분석) |
| README: 외부 검증과 도메인 시프트 | 충족 | [외부 검증](../README.ko.md#외부-검증과-도메인-시프트) |
| README: FP/FN Grad-CAM 보고서 | 충족 | [Grad-CAM과 오류 분석](../README.ko.md#grad-cam과-오류-분석) |
| README: 팀원별 기여 | 일부 충족 | [팀](../README.ko.md#팀원과-기여), 각 팀원이 자신의 항목을 확인 |

## 제약 사항

| 제약 사항 | 상태 | 위치 |
| --- | --- | --- |
| NIH ChestX-ray14를 메인 데이터셋으로 사용, 지표는 "NIH 라벨 기준"으로 명시 | 충족 | [README](../README.ko.md) 안내 |
| Test 라벨을 학습에 사용하지 않음 | 충족 | 기준값과 Temperature는 Out-of-fold 예측으로 산출 |
| 설정값을 환경 변수나 config 파일로 분리 | 충족 | [`.env.example`](../.env.example), [`src/config.py`](../src/config.py), [`src/api/config.py`](../src/api/config.py) |
| GitHub Issue와 PR로 개발 이력 관리 | 충족 | [GitHub 워크플로](github-workflow/README.md) |
| 교육용이며 최종 진단은 의료 전문가가 수행 | 충족 | README 안내, 뷰어, PDF 보고서 |

## 12월 4일 점검 이후 진행 상황

| # | 12월 4일 | 12월 6일 | 변경 사항 | 다음 단계 |
|---|---|---|---|---|
| A1 | 일부 충족 | 충족 | 데이터 로드 코드를 `src/data/dataset.py`에 병합(#46) | - |
| A2 | 누락 | 충족 | PHI를 제거하는 DICOM 업로드(#89), 안전 검사(#119) | - |
| A3 | 일부 충족 | 충족 | 학습 코드(#46)와 API에 CLAHE 적용 | - |
| A4 | 확인 필요 | 충족 | 평가 결과에서 CLAHE 전후 비교 표 작성 | - |
| A5 | 확인 필요 | 충족 | 제거된 영상 5장을 README에 명시 | 발표 자료에 0이 아니라 5로 되어 있는지 확인 |
| A6 | 일부 충족 | 충족 | 보고된 분할의 `leakage_check.txt`를 `docs/results/`에 추가 | - |
| A7 | 확인 필요 | 충족 | `make_splits` 병합(#46) | - |
| B1 | 일부 충족 | 충족 | 학습 코드 병합(#46) | - |
| B2 | 일부 충족 | 충족 | 학습 코드 병합(#46), 번들은 [모델 관리 가이드](api/model-management.md)에 설명 | - |
| B3 | 확인 필요 | 충족 | γ = 0을 선택한 이유와 γ 표 | - |
| B4 | 일부 충족 | 충족 | 모든 모델의 TTA 적용 전후 AUROC, 히트맵 제한 사항 문서화 | - |
| B5 | 완료 | 충족 | README에서 링크 | - |
| B6 | 일부 충족 | 충족 | NPV를 포함한 민감도 90%, 특이도 90% 운영점과 스크리닝 vs 확진 근거 | - |
| C1 | 완료 | 충족 | 평가 결과에 소견별 AUROC와 AUPRC | - |
| C2 | 완료 | 충족 | 공통 소견 기준 하위 집단 표, 10% 이상인 단일 소견 차이 분석 | 하위 집단별 신뢰구간(선택) |
| C3 | 일부 충족 | 충족 | 작은 표본임을 README에 명시, 도메인 시프트 원인 4가지 | 가능하면 더 큰 CheXpert 실행(#138) |
| C4 | 확인 필요 | 충족 | API 히트맵으로 오류 사례와 폐 밖 사례 검토, 지름길 학습 판단 | - |
| D1 | 완료 | 충족 | - | - |
| D2 | 완료 | 충족 | 5개 DenseNet 폴드의 평균 히트맵(#117) | - |
| D3 | 누락 | 일부 충족 | 점수의 서버 중앙값 353 ms, Top-1 히트맵 포함 시 658 ms([벤치마크](performance/2026-12-05_03-03-33_43cb2c5.md), #106) | 히트맵 속도를 개선하거나 README 안내를 유지 |
| D4 | 완료 | 충족 | 새로 디자인한 뷰어(#77) | - |
| D5 | 일부 충족 | 충족 | README의 `docker build`, `docker run` 단계(#140), 12월 6일에 처음부터 끝까지 확인 | - |
| D6 | 확인 필요 | 충족 | 실제 대시보드와 API를 README에 링크 | - |
| D7 | 확인 필요 | 충족 | 빌드 시 아카이브 SHA-256 확인, 배포마다 모델 점수 확인(#119) | - |
| E1 | 누락 | 충족 | API, 대시보드, 모델, 라벨 테스트, CI에서 pytest와 mypy 실행(#88, #108) | - |
| E2 | 누락 | 충족 | README의 결과 섹션과 [모델 평가 결과](model-evaluation-results.md)의 전체 표(#138, #139, #140) | - |
| E3 | 누락 | 일부 충족 | README의 기여 표(#140) | 각 팀원이 자신의 항목을 확인 |
| E4 | 일부 충족 | 일부 충족 | - | 최종 수치로 보고서 업데이트(#140) |
| E5 | 확인 필요 | 미완료 | - | 결과가 확정된 후 발표 자료 업데이트 |
| E6 | 대기 | 충족 | 10월 30일 미팅과 12월 5일 이메일의 멘토 피드백. 항목별 반영 내용은 [멘토 피드백](#멘토-피드백)에 정리 | - |

**12월 6일 합계:** 충족 26, 일부 충족 3, 미완료 1.

항목이 해결되면 위의 행과 이 체크리스트의 해당 요구사항을 함께 업데이트하십시오.

## 멘토 피드백

### 10월 30일 미팅

중간 미팅에서 멘토는 애플리케이션 부분(업로드, API, Grad-CAM, 대시보드, Docker, 프로젝트 관리)이 사실상 완성되었다고 평가했습니다. 문제는 학습이었습니다. MacBook에서 학습하여 느리고 정확도가 낮았습니다. 멘토의 조언과 그 결과는 다음과 같습니다.

| 권고 | 반영 |
| --- | --- |
| GPU(Colab Pro+)에서 학습 | 완료: 모든 모델을 Colab GPU(A100 또는 L4)에서 학습 |
| 정확도와 비용의 균형이 가장 좋은 해상도를 찾아 결과로 제시 | [해상도와 CLAHE 실험](model-evaluation-results.md#resolution-and-clahe-experiment): 224 px vs 320 px, 영상 1장당 CPU 시간 포함. 더 낮은 해상도와 흉부 크롭은 실험하지 않았으며, 폐 밖 영역의 마스킹이나 크롭은 향후 과제로 기재 |
| 하이퍼파라미터, 전처리, 앙상블로 정확도를 높이고 그 과정을 문서화 | Focal Loss γ, 클래스 가중치, CLAHE, 해상도, 두 아키텍처의 5-Fold 앙상블, Flip TTA, Temperature Scaling을 각각 측정([모델 평가 결과](model-evaluation-results.md)) |
| 약 96–97% 정확도 | NIH ChestX-ray14는 대부분의 라벨이 음성이므로 단순 정확도는 오해를 일으킵니다. 과제 명세의 지표는 Mean AUROC 0.80 이상이며, 앙상블은 0.8478로 발표된 DenseNet-121 결과(CheXNet: 약 0.84)와 비슷합니다 |
| 다른 데이터셋으로 외부 검증 | 완료: CheXpert, 도메인 시프트 원인 4가지(#76, #138) |
| 명세가 요구하는 모든 지표를 보이게 하기(채점자가 저장소를 명세와 대조할 수 있음) | 이 체크리스트와 README의 [결과](../README.ko.md#결과) 섹션 |
| "대시보드"가 전체 환자 개요를 뜻하는지 확인 | 과제 명세의 대시보드는 영상 1장에 대한 판독 보조 화면(업로드, 14개 점수, Grad-CAM 오버레이, 색상 구분)이며, 그대로 구현했습니다. 개요 페이지는 추가하지 않았습니다 |
| 선택: 클라우드 배포 | 완료: API는 HTTPS와 CI/CD를 갖춘 VPS, 대시보드는 Render(#80, #90) |
| 선택: Grad-CAM 설명을 포함한 보고서 생성 | 완료: 요약 페이지와 선택한 소견별 Grad-CAM 페이지가 있는 한국어 또는 영어 PDF 보고서(#89) |
| 선택: 데이터베이스를 갖춘 작은 병원 시스템, 소견에 대한 더 쉬운 설명 | 미완료 |
| 선택: 불확실성 추정 같은 보너스 과제 | 미완료([보너스 과제](#보너스-과제-선택) 참고) |
| UI를 계속 다듬기 | 대시보드 재디자인(#77), 뷰어 확대, PDF 보고서, DICOM 업로드(#89) |

### 12월 5일 이메일

멘토는 대시보드와 저장소에 대한 AI 코드 리뷰를 검토하고, 제출 전에 중요한 항목을 수정하라고 권했습니다. 이 리뷰는 12월 5일 이전의 저장소를 기준으로 작성되었으며, 아래 표에 각 항목이 어디에서 반영되었는지 정리했습니다.

**대시보드(기능과 UX)**

| 피드백 | 반영 |
| --- | --- |
| 검사별 화면에 빠진 내용이 없으며, 작은 UX 문제는 수정하지 않아도 됨 | 변경 없음 |
| 예: 촬영일 기본값을 오늘로 | 완료: 환자 정보 양식의 기본값은 오늘이며 미래 날짜를 거부(#89) |
| 예: 항목이 많아지면 왼쪽 패널에 세로 스크롤이 생김 | 멘토의 말대로 그대로 유지 |
| 모델 정확도를 얼마나 개선했는지 제출 | [모델 비교](model-evaluation-results.md#model-comparison): 단일 체크포인트 0.8299 → TTA를 적용한 앙상블 0.8478 Mean AUROC |

**코드 리뷰: 높음**(멘토가 수정을 요청한 4가지)

| # | 피드백 | 반영 |
| --- | --- | --- |
| 1 | Ruff의 `models` 제외 설정이 `src/models/`까지 제외하여, 죽은 코드의 정의되지 않은 이름이 가려짐 | 제외 경로를 루트 기준(`./models`)으로 변경, 죽은 함수 삭제, `src/models` lint 적용(#108) |
| 2 | CI가 ruff만 실행하여 테스트되지 않은 코드가 운영 환경에 배포됨 | CI에서 ruff, pytest, mypy를 실행하고, 배포 워크플로는 이 검사를 통과한 뒤에만 실행(#108) |
| 3 | 요청 한도가 전역이라 한 사용자가 모든 사용자를 막을 수 있음 | 클라이언트 IP별(IPv6는 /64 단위), 대시보드 요청은 사용자별 한도(#108, Render의 사용자 IP 처리는 #149에서 수정) |
| 4 | 느린 업로드 동안 하나뿐인 추론 슬롯이 점유됨 | 업로드를 읽고 검증한 뒤에만 슬롯을 잡으며, 짧은 대기열을 둠(#108) |

**코드 리뷰: 중간**

| # | 피드백 | 반영 |
| --- | --- | --- |
| 5 | `/predict`가 대시보드가 버리는 Grad-CAM을 계산함 | `include_heatmap=false`, 대시보드는 Top-1 히트맵을 한 번만 요청(#98) |
| 6 | Grad-CAM이 DenseNet-121의 폴드 0만 설명함 | DenseNet-121 5개 폴드 전체의 평균, 뷰어와 PDF에 명시(#117) |
| 7 | 경로마다 예외 처리가 다르고, 영상을 두 번 디코딩함 | 400/422/503 오류를 일관되게 처리, 모델 입력용 디코더 하나(#110, #111) |
| 8 | `/health`가 하드코딩됨 | 시작 시 워밍업 예측, `/health`가 실제 모델 상태를 반환(#110) |
| 9 | `/uptime`이 요청마다 UptimeRobot을 호출함 | 결과를 캐시하고, 느린 UptimeRobot 호출이 스레드를 막지 않음(#119) |
| - | 추론 경로가 두 개(단일 모델과 앙상블) | 단일 모델 경로를 삭제하고 앙상블만 제공(#117) |

**코드 리뷰: 낮음과 제안**

| 피드백 | 반영 |
| --- | --- |
| 모델 가중치가 Git에 커밋됨 | 더 이상 추적하지 않으며(#113), 모델은 Hugging Face에서 다운로드. 이전 파일은 Git 기록에 남아 있음 |
| 디버그용 `print` | `logging`으로 교체(#113) |
| 레이블 목록이 세 곳에 중복됨 | API는 하나의 정의를 사용하고 시작 시 모델의 레이블을 확인(#113). 대시보드는 자체 복사본을 두고 모든 API 응답을 이것과 대조 |
| 레거시 `is_stub`, `schema_version="0.1"` | 삭제, 스키마 버전 1.0(#113) |
| `root`로 배포, 중복된 SSH 정리 단계 | 전용 `deploy` 사용자(#113) |
| 루트 `compose.yaml`이 동작하지 않음 | 로컬 개발용으로 수정(#113) |
| 대시보드 이미지가 PyTorch를 설치함 | `requirements/dashboard.txt`만 설치하는 `python:3.11-slim` 기반 대시보드 이미지(#117) |
| 원본 해상도의 오버레이 | 표시 크기로 생성(#117) |
| API 이미지가 전체 `python:3.11` 기반의 단일 단계 빌드 | 변경 없음 |
| 저장소에 학습, 평가, 분할 코드가 없음 | 추가: 데이터 준비, 학습, 평가, Grad-CAM 분석, 예측(#42, #46) |
| 기준값과 Temperature를 어느 분할에서 구했는지 문서화 | Out-of-fold 예측이며 Test 세트는 사용하지 않음([운영점](model-evaluation-results.md#operating-points-for-screening-and-confirmation), [확률 보정](model-evaluation-results.md#calibration)) |
| DICOM 지원 | 환자 정보를 제거하는 DICOM 업로드(#89, #119) |
| 가짜 모델을 쓰는 엔드포인트 테스트, API–대시보드 계약 테스트, 전처리 테스트 | 추가: 전처리 테스트(#88), API–대시보드 계약 테스트(#117), 가짜 앙상블을 쓰는 엔드포인트 테스트(#119) |

## 보너스 과제 (선택)

시도하지 않음: Monte Carlo Dropout 불확실성 추정, Vision Transformer, Out-of-Distribution 탐지.
