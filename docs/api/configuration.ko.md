# 설정 (Configuration)

[English](configuration.md) | [한국어](configuration.ko.md)

환경 변수 이름은 [.env.example](../../.env.example)을 참조하세요. 실제 인증 정보는 절대 커밋하지 마세요.

## 프로덕션 설정

| 변수 | 용도 |
|---|---|
| `HF_REPO_ID` | 아티팩트 저장소 |
| `HF_REVISION` | 변경 불가능한(immutable) 아티팩트 리비전 권장 |
| `MODEL_ARCHIVE_NAME` | 아카이브 파일 이름 |
| `MODEL_ARCHIVE_SHA256` | 예상 아카이브 다이제스트(SHA256) |
| `MODEL_BUNDLE_DIR` | `/workspace/models/` 하위의 컨테이너 내 모델 경로 |
| `HF_TOKEN_FILE` | 토큰 파일의 호스트 경로 (현재 빌드에서 필수) |
| `API_DOMAIN` | 프로토콜(scheme)이나 후행 슬래시 없는 공개 호스트 이름 |
| `UPTIMEROBOT_MONITOR_KEY` | 모니터 전용 시크릿 키 |
| `LOG_LEVEL` | API 로그 레벨; 기본값은 `INFO`, `DEBUG` 설정 시 Grad-CAM 단계 추가 |
| `DASHBOARD_API_KEY` | 대시보드와 공유하는 선택적 시크릿 키; 세션별 요청 속도 제한을 활성화합니다. 두 서비스에 동일한 값을 사용하세요 |
| `IMAGE_TAG` | 애플리케이션 이미지 태그; 워크플로우에서는 커밋 SHA 사용 |
| `API_URL` | 대시보드 백엔드 기본 URL |

GitHub Actions 시크릿: `VPS_HOST`, `VPS_SSH_KEY`, `VPS_KNOWN_HOSTS`. 워크플로우는 호스트의 `.env` 파일에서 프로덕션 모델, 모니터링 및 대시보드 키 설정을 로드합니다. 토큰 파일과 환경 변수 파일의 접근 권한을 제한적으로 유지하세요.

## 명령어 규칙

예제를 실행하기 전에 환경에 맞게 아래의 예시 셸 변수를 설정하세요. 이 변수들은 새로운 애플리케이션 요구 사항이 아닙니다.

```bash
export API_URL=[https://api.example.com](https://api.example.com)
export DEPLOY_DIR=/path/to/checkout
export COMPOSE_PROJECT=your-project-name
export SAMPLE_IMAGE=/path/to/non-identifiable-sample.png
```

프로덕션 호스트를 점검하려면 실제 워크플로우에서 사용하는 프로젝트 이름과 체크아웃 경로를 설정한 후 다음을 정의하세요:

```bash
cd "$DEPLOY_DIR"
compose() {
  docker compose --project-name "$COMPOSE_PROJECT" --env-file .env -f deploy/compose.prod.yaml "$@"
}
compose config --quiet
```

변경 작업(mutating operations) 시에는 의도한 `IMAGE_TAG`와 검증된 설정을 사용하세요. 일상적인 점검 시에는 이를 변경할 필요가 없습니다.

## 기준 소스 (Sources of truth)

| 설정 | 구현 위치 |
|---|---|
| 업로드 형식, 바이트, 해상도 및 픽셀; 요청 속도 및 동시성 제한 | [config.py](../../src/api/config.py) |
| 런타임 사용자, 의존성, 워커, 신뢰할 수 있는 프록시 헤더 | [Dockerfile](../../Dockerfile) 및 [requirements](../../requirements.txt) |
| 헬스 체크, 권한(capabilities), 포트 및 로깅 | [프로덕션 Compose](../../deploy/compose.prod.yaml) |
| 프록시 요청 본문 크기 제한 | [Caddyfile](../../Caddyfile) |
| 배포 경로 및 프로젝트 이름 | [워크플로우](../../.github/workflows/deploy-api.yaml) |

애플리케이션 상수를 변경하려면 다시 빌드해야 합니다. 이전 기록 값은 [테스트](testing.ko.md)에 기록되어 있습니다.