# VisionX 배포 개요

[English](deployment.md) | [한국어](deployment.ko.md)

현재 배포 환경은 Render에 배포된 Streamlit 대시보드와 VPS에 배포된 FastAPI 추론 서비스라는 두 개의 독립적인 서비스로 구성되어 있습니다. 대시보드는 HTTPS를 통해 API로 서버 측 요청을 전송하며, Hugging Face는 API 이미지 빌드 시 사용되는 모델 번들을 저장합니다.

| 구성 요소 | 배포 가이드 | 설정 진입점 |
| --- | --- | --- |
| Render의 Streamlit 대시보드 | [대시보드 배포](dashboard/deployment.ko.md) | `Dockerfile.streamlit` 및 Render 서비스 설정 |
| 프로덕션 VPS의 FastAPI | [API 배포](api/deployment.ko.md) | 프로덕션 Compose 및 API 배포 워크플로우 |
| 모델 아티팩트 | [모델 관리](api/model-management.ko.md) | 고정된 Hugging Face 리비전 및 아카이브 체크섬 |

## 배포 및 검증

1. 해당 배포 가이드에 따라 API를 배포합니다. `/health` 엔드포인트와 샘플 예측을 검증하세요.
2. Render 대시보드의 `API_URL`을 외부에서 접근 가능한 API의 HTTPS 기본 URL로 설정합니다.
3. 대시보드를 배포하고 `/_stcore/health`를 검증합니다.
4. 예측 및 특정 소견별 Grad-CAM을 포함하여 대시보드 [수동 검증 체크리스트](dashboard/testing-and-operations.ko.md)를 완료합니다.

대시보드 프로세스가 정상 상태라고 해서 API 또는 모델 추론이 사용 가능하다는 것을 증명하지는 않습니다. 각 서비스와 전체 사용자 흐름을 개별적으로 점검하세요.

## 이전 Render API 설정

이 파일의 이전 내용은 [Render API 배포](legacy/render-api-deployment.md)에 보존되어 있습니다. 해당 가이드는 현재의 Streamlit 서비스 배포가 아닌 Render에서 FastAPI를 호스팅하던 방식을 설명합니다. 과거의 메모리 관측치는 이전 기록이므로 대시보드의 리소스 크기를 산정하는 기준으로 사용해서는 안 됩니다.