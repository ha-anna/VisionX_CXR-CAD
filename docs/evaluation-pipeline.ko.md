[English](evaluation-pipeline.md) | [한국어](evaluation-pipeline.ko.md)

# 평가 파이프라인: 조사와 권장안

**이슈 #66에 대한 VisionX CXR-CAD 조사 메모**

목표: 새로운 VisionX 모델이나 앙상블을 반복 가능한 방법으로 평가하고, 배포된 앙상블과 비교하는 방법을 정합니다.

## 권장안

1. **모든 모델을 번들로 다룹니다.** API가 이미 불러오는 형식, 즉 `inference_config.json`과 체크포인트가 들어 있는 `models/` 디렉터리입니다(`src/models/inference.py`의 `load_ensemble_models` 참고). 배포된 앙상블은 `MODEL_BUNDLE_DIR`에 있는 번들입니다. 후보 모델도 또 하나의 번들일 뿐이므로, 하나의 평가기로 둘 다 평가할 수 있습니다.
2. **첫 버전은 GPU Colab 런타임에서 명령 하나로 실행합니다:** `python scripts/evaluate.py --config configs/eval.yaml`. Colab 노트북은 저장소를 클론하고 이 명령을 호출하기만 합니다. Dev Container에서는 작은 부분집합(`--limit`)으로 명령이 동작하는지 먼저 확인합니다.
3. **첫 버전에서는 GitHub Actions를 사용하지 않습니다.** 저장소에 아직 CI가 없고, 표준 러너에는 GPU가 없으며, 테스트 데이터와 체크포인트는 너무 크고 러너에 올려서도 안 됩니다.
4. **로직은 `src/evaluation/`에 두고** `scripts/README.md`의 요청대로 `scripts/evaluate.py`는 짧게 유지합니다.

Colab을 쓰는 이유: 체크포인트와 환자 단위 데이터 분할이 Google Drive에 있고, 노트북이 이미 Kaggle에서 NIH 영상을 내려받으며, GPU를 쓰면 실행이 몇 분이면 끝나고, 새 인프라가 필요 없습니다.

## 현재 있는 것

| 위치 | 내용 | 재사용할 부분 |
| --- | --- | --- |
| Colab 노트북 `cxr_cad_colab`(출력에 X선 영상이 있어 Git 밖에 보관) | 학습과 평가를 한 노트북에서 합니다. `evaluate.run_full_evaluation`이 클래스별 AUROC/AUPRC, out-of-fold 예측에서 정한 임계값, 확률 보정, 하위 집단을 계산합니다. | 지표 함수(AUROC, AUPRC, 민감도/특이도/PPV/NPV, Youden 임계값), 환자 단위 데이터 분할, 환자 중복 검사 |
| `src/models/inference.py` | `load_ensemble_models`, `preprocess_tensor`, `calibrate_ensemble_scores` | API와 똑같이 번들을 불러오고 전처리하는 부분 |
| `src/api/main.py` | `inference_config.json`에서 `thresholds_calibrated[label]["Youden J"]`를 읽습니다. | 서비스와 같은 임계값 규칙을 평가에 사용 |
| `src/evaluation/`, `scripts/`, `tests/` | 비어 있음(README만 있음) | 구현을 둘 곳 |

### 노트북의 수동 작업

- 경로(`NIH_ROOT`, `WORK_DIR`)를 셀에서 직접 고쳐야 하며, 셀을 순서대로 실행해야 합니다.
- Colab 전용 설정(`drive.mount`, `!pip`, Kaggle 다운로드)이 셀 안에 섞여 있습니다.
- 소스 모듈을 `%%writefile`로 노트북에 써 넣기 때문에 `src/` 옆에 코드 사본이 하나 더 생깁니다.
- 평가는 같은 노트북에서 학습한 모델만 처리합니다(체크포인트 이름 `{arch}_g{gamma}_f{fold}.pth`, 모든 fold 평균). 임의의 모델을 평가하거나 두 모델을 비교할 수 없습니다.
- 일부 보고서 열은 사람이 직접 채웁니다(`interpretation`, `gradcam_analysis`, `manual_category`).

### 메워야 할 부분

1. **후보 모델과 배포 모델의 비교가 없습니다.** 이것이 이 작업의 핵심입니다.
2. **전처리가 서비스와 같아야 합니다.** 노트북은 캐시된 224×224 CLAHE 배열을 평가하지만, API는 업로드된 영상마다 번들 설정으로 `preprocess_tensor`를 적용합니다. 평가기는 번들 설정에서 전처리를 읽어야 하고, 첫 실행에서 캐시가 그 설정과 일치하는지(특히 `applied_before_resize`) 확인해야 합니다.
3. **`predict_ensemble_raw`는 영상을 한 장씩 처리합니다.** 테스트 영상 약 1만 7천 장에는 `preprocess_tensor`와 불러온 모델을 재사용하는 배치 버전이 필요합니다.
4. **캐시된 예측 파일 이름에 모델만 들어 있어**, 데이터 분할이나 전처리가 바뀐 뒤에도 오래된 결과가 재사용될 수 있습니다. 첫 버전은 예측 파일을 명시적으로 쓰고 숨은 캐시를 재사용하지 않습니다.

## 실행을 재현하는 데 필요한 입력

모든 입력은 설정 파일 하나(`configs/eval.yaml`)에 넣습니다. 실행 시 `run_manifest.json`에 기록합니다.

| 입력 | 출처 | 참고 |
| --- | --- | --- |
| 모델 버전 | 후보 모델과 배포 앙상블의 번들 디렉터리 | `inference_config.json`과 모든 체크포인트의 SHA-256을 기록합니다. 배포 번들은 `docs/deployment.md`에 있는 압축 파일 이름과 Hugging Face 리비전도 기록합니다. |
| 추론 설정 | 번들에서 읽음: `preprocessing`, `use_tta`, `archs`, `temperatures` | 평가가 서비스와 일치하도록 첫 버전에서는 덮어쓸 수 없습니다. 배치 크기와 장치는 자유롭게 정할 수 있습니다. |
| 환자 단위 데이터 분할 | 분할 목록 CSV: `image`, `patient_id`, `split`, 14개 레이블 열 | 노트북의 `make_splits`가 한 번 만들었습니다(시드 42, 환자 기준 85/15 `GroupShuffleSplit`). `split == "test"`만 평가합니다. SHA-256을 기록합니다. 데이터셋 메타데이터이므로 Git에 넣지 말고 팀 저장 공간으로 공유합니다. |
| 임계값 설정 | 각 번들 `inference_config.json`의 `thresholds_calibrated`, 기준 `Youden J` | 임계값은 테스트셋이 아니라 out-of-fold 검증 예측으로 정해야 합니다. 임계값이 없는 후보 번들은 임계값과 무관한 지표만 받습니다. |
| 영상 | NIH ChestX-ray14 영상 폴더 | 경로는 설정 파일에서 지정합니다. |

## 실행 방법 선택지

테스트셋: 약 1만 7천 장(약 11만 2천 장의 15%)입니다. 체크포인트 10개를 좌우 반전 TTA 유무로 실행하면 순전파가 약 34만 번입니다. 번들은 약 220 MB입니다(추정: `models/best`처럼 28 MB인 DenseNet-121 체크포인트 5개와 더 작은 EfficientNet-B0 체크포인트 5개). 실제 실행 시간은 첫 실행에서 측정해 여기에 기록합니다.

| | 로컬 명령(Dev Container) | GitHub Actions(수동) | GPU 노트북(Colab) |
| --- | --- | --- | --- |
| 하드웨어 | 컨테이너에서 CPU만 사용 | 표준 러너, GPU 없음 | GPU(요금제에 따라 T4/L4/A100) |
| 실행 시간 | 전체 테스트셋은 몇 시간 걸릴 가능성이 높음, 작은 부분집합은 충분 | CPU 한계는 같고 작업 시간 제한도 있음 | 몇 분(추정) |
| 결과물 저장 | 로컬 폴더(출력은 Git이 무시) | 워크플로 아티팩트, 크기와 보관 기간 제한 | Google Drive |
| 데이터와 가중치 | 로컬에 내려받아야 함 | 러너에 올려야 함. 환자 유래 데이터와 가중치는 올리면 안 됨 | 체크포인트와 데이터 분할이 이미 Drive에 있음, 영상은 Kaggle에서 다운로드 |
| 추가 작업 | 없음 | 저장소에 첫 워크플로 작성 | 얇은 래퍼 노트북 |

API를 호스팅하는 Render는 선택지가 아닙니다. `docs/deployment.md`에 따르면 예측 한 번만으로도 512 MB 제한을 넘을 수 있습니다.

이후 단계에서, 저장된 예측 CSV로 지표만 다시 계산하는 수동 실행 워크플로를 추가할 수 있습니다(CPU만, 작은 파일). 이를 위해서는 스크립트에 `--from-predictions` 모드가 필요합니다.

## 첫 버전의 출력

모든 파일은 실행마다 출력 디렉터리 하나에 저장됩니다.

| 파일 | 내용 |
| --- | --- |
| `run_manifest.json` | 설정, 번들과 분할 목록의 SHA-256, git 커밋, 라이브러리 버전, 날짜, 환자 중복 검사 결과 |
| `predictions_<name>.csv` | 모델마다 `image`, `patient_id`, 소견별 보정된 점수 |
| `metrics_per_finding.csv` | 모델과 소견마다: 양성 수, 유병률, AUROC, AUPRC, 모델의 `Youden J` 임계값에서의 민감도, 특이도, PPV, NPV |
| `comparison.csv` | 소견별 후보 모델과 배포 앙상블을 나란히 비교하고 차이를 표시 |
| `report.md` | 평균 지표를 담은 짧은 요약 표 |

NIH ChestX-ray14의 레이블은 텍스트에서 자동 추출되었으므로, 이 수치는 임상 성능이 아니라 그 레이블과의 일치도를 나타냅니다.

## 첫 버전에 포함하지 않는 것

환자 단위 bootstrap 신뢰구간, 하위 집단 분석(성별, 나이, 촬영 방향), 보정 오차, Grad-CAM, 외부 검증, GitHub Actions 워크플로. 기본 실행이 동작하면 각각 별도 이슈로 추가할 수 있습니다.

## 남은 질문

- 팀은 분할 목록과 NIH 영상을 어디에 보관할 것인가(Drive 폴더 또는 다른 저장 공간)?
- 배포 번들의 전처리 설정(`applied_before_resize`)이 노트북 캐시를 만든 방식과 일치하는가?
- 출력 열은 "Model performance report and score guide" 이슈의 표 형식과 맞아야 합니다.

## 구현

연결된 구현 이슈(75)에서 추적합니다.
