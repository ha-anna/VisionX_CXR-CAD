# 모델 관리

[English](model-management.md) | [한국어](model-management.ko.md)

![추론 파이프라인](assets/inference.svg)

## 아티팩트 수명 주기

[Dockerfile](../../Dockerfile)은 필수 BuildKit 토큰 시크릿을 사용하여 Hugging Face 아카이브를 다운로드하고, SHA-256을 검증한 뒤 `/workspace/models` 하위에 압축을 풀고, `inference_config.json`을 확인한 후 아카이브를 삭제합니다. 변경 불가능한(immutable) 저장소 리비전을 사용하세요. 아티팩트는 이미지에 내장되므로 애플리케이션 시작 시 별도로 다운로드하지 않습니다.

앙상블 번들은 `inference_config.json`과 `models/` 디렉터리로 구성됩니다. 설정 파일은 `class_names`, `archs`, `model_files`, `preprocessing`, `use_tta`, `temperatures`, 그리고 선택적 항목인 `thresholds_calibrated`를 정의합니다. 체크포인트 개수나 특정 릴리스용 파일 이름이 고정되어 있다고 가정하지 마세요. API는 이 외의 다른 번들 형식을 허용하지 않습니다.

### 번들 호환성

- `archs`의 모든 항목에는 `model_files` 내에 최소 하나 이상의 체크포인트가 있어야 합니다. 예측 시 첫 번째 아키텍처를 기준으로 인덱싱하며 각 아키텍처에 속한 모델들의 결과를 평균합니다.
- 지원되는 아키텍처는 `densenet121`과 `efficientnet_b0`입니다. 체크포인트 파일명(확장자 제외)을 오른쪽에서부터 밑줄(`_`) 기준으로 세 부분으로 나누었을 때, 첫 번째 부분이 설정된 아키텍처와 일치해야 합니다. 예를 들어 `densenet121_fold_0.pth`는 이러한 명명 구조를 따릅니다.
- 최소 하나 이상의 `densenet121` 체크포인트를 포함해야 합니다. `/predict` 및 `/gradcam`은 포함된 모든 `densenet121` 체크포인트의 Grad-CAM을 평균합니다.
- `class_names`는 [settings.py](../../src/dashboard/settings.py)에 정의된 대시보드의 14개 레이블 이름과 일치해야 합니다. 체크포인트의 출력 순서와 내보낸 보정(calibration) 설정 역시 해당 목록과 일치해야 합니다.
- 모든 클래스에 사용 가능한 온도(temperature) 값과 호환되는 전처리 설정을 제공해야 합니다. 일부 설정은 추론 시점에 처음 사용되므로, 시작 시 1회의 웜업(warm-up) 예측을 실행하며 실패할 경우 `/health`는 503을 반환합니다.

로더(loader)가 위 요구 사항을 모두 명시적으로 검증하지는 않습니다. 새 번들을 적용하기 전에 전체 예측 및 특정 소견에 대한 Grad-CAM이 정상 작동하는지 반드시 검증하세요.

## 추론

로더는 모델을 구성하고, `weights_only=True` 옵션으로 가중치를 로드하며, 상태 딕셔너리(state dictionary)를 검증한 후 평가 모드(evaluation mode)로 전환합니다. 전처리 과정에서는 그레이스케일 디코딩(모든 경로에서 단일 디코더로 OpenCV 사용; Pillow는 업로드 검증에만 사용), 설정된 CLAHE/리사이즈 순서, 3채널 변환 및 정규화를 수행합니다. 선택적 좌우 반전(horizontal-flip) TTA는 모델별로 시그모이드(sigmoid) 점수를 평균하며, 점수는 먼저 아키텍처 내부에서 평균된 후 아키텍처 간에 다시 평균됩니다. 레이블별 보정(calibration)은 클램핑(clamping)된 점수를 로짓(logit)으로 변환하고 온도 값으로 나눈 뒤 시그모이드를 적용합니다. Youden J 임계값이 제공된 경우 보정된 점수에 적용됩니다.

Grad-CAM은 모든 DenseNet-121 폴드(folds)의 활성화 맵을 각각 0–1 범위로 스케일링한 뒤 평균합니다. EfficientNet 멤버와 반전된 TTA 뷰는 포함되지 않습니다(좌우 반전은 지원되지만 CPU에서 각 맵 생성 시간을 약 1초 내외로 유지하기 위해 비활성화되어 있습니다). 활성화(activations)와 그래디언트(gradients)를 캡처하여 맵을 정규화하고 리사이즈한 뒤, 표시 크기(최대 1024 px)로 원본 이미지와 블렌딩하여 PNG 오버레이로 인코딩합니다. 예측 경로에서는 `include_heatmap=false`로 호출되지 않는 한 Top-1 오버레이를 계산하며, 대시보드는 이를 건너뛰고 특정 소견별 맵을 별도로 요청합니다. 보정 및 설명 결과는 임상적 유효성을 입증하지 않습니다.

## 아티팩트 업데이트

일치하는 체크포인트와 설정 파일을 내보내고, 번들로 패키징한 뒤 아카이브의 `sha256sum`을 계산하여 업로드하세요. 변경 불가능한 리비전을 기록하고 프로덕션 아티팩트 설정을 함께 업데이트합니다. 이후 배포 워크플로우를 트리거하고 애플리케이션 시작, 예측, 임계값 및 Grad-CAM 동작을 검증하세요. 애플리케이션 커밋 해시와 모델 리비전을 모두 기록해 두고, 복구를 위해 이전 아티팩트 설정을 보존하세요.

비루트(non-root) 런타임 그룹에는 압축 해제된 번들에 대한 읽기 및 디렉터리 탐색(traversal) 권한이 있어야 하며, Dockerfile에서 이러한 권한을 설정합니다.

출처: [추론 구현체](../../src/models/inference.py). 이 문서 검토 시 실제 내보낸 번들 파일은 제공되지 않았습니다.