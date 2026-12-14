# 프로덕션 배포

[English](deployment.md) | [한국어](deployment.ko.md)

![배포 파이프라인](assets/deployment.svg)

## 사전 요구 사항

Git, Docker Engine, Compose 및 BuildKit이 설치된 Linux VPS, 저장소 접근 권한, 설정된 API 호스트 이름을 해당 호스트로 연결하는 DNS, HTTP/HTTPS 연결 가능 여부, SSH 배포 인증 정보 및 검증된 호스트 키, 프로덕션 `.env` 및 모델 토큰 파일이 필요합니다. 변수 이름은 [설정](configuration.ko.md)을 참조하세요. 워크플로우는 체크아웃 디렉터리를 소유하고 `docker` 그룹에 속한 `deploy` 사용자로 연결되며, 체크아웃 경로와 프로젝트 이름은 워크플로우에 고정되어 있습니다. 호스트를 변경하려면 해당 설정을 업데이트해야 합니다.

## 자동화 배포

[deploy-api.yaml](../../.github/workflows/deploy-api.yaml)이 기준이 됩니다. 워크플로우는 CI를 실행하고, 브랜치와 커밋을 검증한 뒤, 엄격한 SSH 호스트 검증을 통해 연결하여 서버 측 잠금(lock)을 획득하고, 변경 사항이 남아 있는(dirty) 체크아웃을 거부하며, `main` 브랜치를 가져와 정확한 커밋을 체크아웃합니다. 또한 시크릿 값을 출력하지 않고 Compose 설정을 검증하며, 기존 서비스가 실행 중인 상태에서 새 API 이미지를 빌드하고, Caddy 이미지를 풀(pull)한 뒤 서비스를 교체하고 헬스 체크 완료를 기다립니다. 이후 Caddy 설정을 검증/재로드하고 공개 HTTPS 헬스 상태를 확인합니다. 임시 SSH 인증 정보는 작업 후 정리됩니다.

빌드 과정에서 모델 아카이브를 다운로드하고 검증하며, API는 내장된 아티팩트와 함께 시작됩니다. Caddy는 HTTP/HTTPS 포트를 외부에 게시하고 내부적으로 요청을 전달합니다. 명명된 볼륨(named volumes)은 Caddy 상태를 보존합니다.

## 검증

[설정](configuration.ko.md)에 정의된 `compose` 헬퍼 함수를 사용하세요.

```bash
compose ps
compose logs --tail=100 api caddy
curl --fail "${API_URL}/health"
```

기능 스모크 체크(smoke checks)는 [테스트](testing.ko.md)를 따르세요. 빌드가 성공했다고 해서 시작까지 성공했다고 가정하지 마세요.

## 장애 및 복구

자동 롤백은 구현되어 있지 않습니다. 개입하기 전에 워크플로우 로그와 실행 중인 컨테이너를 먼저 점검하세요. 마지막으로 정상 작동이 확인된(known-good) 커밋, 이미지 및 모델 설정을 기록해 두세요. 승인된 복구 배포 절차를 사용하여 호환되는 소스 및 아티팩트 설정으로 복원하며, `main` 브랜치에서 리버트(revert)를 수행하면 일반 배포 워크플로우를 트리거할 수 있습니다. 이미지 태그를 지정하지 않은 상태로 무작정 `compose up`을 실행하지 마세요. 검증된 롤백 절차 마련은 추후 과제로 남아 있습니다.

## 로컬 개발 주의 사항

루트 디렉터리의 `compose.yaml`은 로컬 개발 전용입니다. 저장소가 마운트된 `dev` 이미지에서 API와 대시보드를 실행하며 `models/` 디렉터리에 모델 번들이 존재할 것을 요구합니다(`make download-models`). `make docker-up`으로 시작할 수 있으며, API는 `localhost:8000`에서, 대시보드는 `localhost:8501`에서 실행됩니다. 프로덕션 환경에서는 `deploy/compose.prod.yaml`을 사용합니다.

API 및 대시보드 호스팅 구성에 대한 자세한 내용은 [배포 개요](../deployment.ko.md)를 참조하세요. 이전의 Render 기반 FastAPI 배포 가이드는 [레거시 문서](../legacy/render-api-deployment.md)에 보존되어 있습니다. 프로덕션 배포는 GitHub Actions 워크플로우와 Caddyfile을 통해 구현됩니다.