# 아키텍처

[English](architecture.md) | [한국어](architecture.ko.md)

![런타임 아키텍처](assets/architecture.svg)

브라우저는 Streamlit과 상호작용하며, Streamlit은 FastAPI로 서버 측 HTTP 요청을 전송합니다. Caddy는 TLS를 종료(terminate)하고 Docker 네트워크를 통해 요청을 전달하며, 프로덕션 환경에서는 API 포트가 외부로 노출되지 않습니다. 현재 프로덕션 호스트는 VPS이며, 대시보드는 별도로 배포됩니다.

## 시작(Startup)

FastAPI lifespan은 `MODEL_BUNDLE_DIR` 경로를 확인하고 `inference_config.json`에 정의된 앙상블 모델을 로드합니다. 해당 파일이 없거나 레이블이 `src/data/labels.py`와 다를 경우 시작에 실패합니다. 앙상블 임계값(threshold)이 설정된 경우 모든 레이블을 포함해야 하며 `[0,1]` 범위 내의 숫자여야 합니다. 필수 아티팩트를 로드할 수 없으면 시작이 실패합니다. 로드된 모델은 메모리에서 재사용됩니다. 프로덕션 환경에서는 CPU와 단일 Uvicorn 워커를 사용합니다.

## 요청 수명 주기

![요청 보호](assets/request-protection.svg)

요청 속도 제한(Rate limiting)은 미들웨어로서 클라이언트 및 엔드포인트별로 가장 먼저 실행됩니다. 이후 FastAPI가 멀티파트(multipart) 업로드를 수신 및 파싱하고, 엔드포인트가 이를 검증합니다. 유효한 요청만 공유 추론 슬롯(shared inference slot)을 점유하며, 503 에러가 반환되기 전까지 최대 `INFERENCE_QUEUE_TIMEOUT_SECONDS` 동안 대기합니다. 이 슬롯은 모델 연산을 보호하며 `finally` 블록에서 해제됩니다. 비용이 큰 모델 연산은 스레드 풀에서 실행되며, 모델 락(lock)이 공유 연산을 보호합니다. 헬스 체크(Health) 요청은 속도 제한과 추론 슬롯을 우회합니다. Caddy는 요청 본문 크기 제한을 읽기(read) 단계에서 적용하므로 반드시 미들웨어 실행 전에 적용되는 것은 아닙니다.

## 추론

![추론 파이프라인](assets/inference.svg)

집계(aggregation) 및 보정(calibration)에 대한 자세한 내용은 [모델 관리](model-management.ko.md)를 참조하세요. 단일 호스트 배포, 프로세스 로컬 제한, 그리고 영구 추론 큐(durable inference queue) 대신 짧은 인프로세스(in-process) 대기를 사용하는 것은 현재 의도적으로 설정된 제약 사항입니다.

출처: [API 진입점](../../src/api/main.py), [미들웨어](../../src/api/middleware/), [추론 슬롯](../../src/api/inference_slot.py), [프로덕션 Compose](../../deploy/compose.prod.yaml), [추론](../../src/models/inference.py).