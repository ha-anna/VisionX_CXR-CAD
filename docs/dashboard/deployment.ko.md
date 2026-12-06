[English](deployment.md) | [한국어](deployment.ko.md)

# Render에 Streamlit 대시보드 배포

대시보드는 별도의 Render 웹 서비스로 배포합니다. 저장소의 `Dockerfile.streamlit`을 사용하며, 따로 배포된 API에는 `API_URL`로 연결합니다. 이전 Render API 가이드는 [별도로 보관되어](../legacy/render-api-deployment.md) 있습니다.

## 서비스 설정

| Render 설정 | 값 |
| --- | --- |
| Service type | Web Service |
| Language or runtime | Docker |
| Repository and branch | 대시보드 릴리스에 사용할 저장소와 브랜치 |
| Root directory | 저장소 루트 |
| Dockerfile path | `./Dockerfile.streamlit` |
| Docker build context | 저장소 루트(`.`) |
| 환경 변수 `API_URL` | FastAPI 서비스의 공개 HTTPS 기본 URL |
| 환경 변수 `DASHBOARD_API_KEY` | API의 `.env`에 있는 것과 같은 시크릿. 선택 사항이며, 사용자별 요청 한도를 사용할 수 있게 합니다 |
| 환경 변수 `DASHBOARD_PROXY_HOPS` | 선택 사항. 기본값 `2`는 Render에 맞는 값입니다(Cloudflare, 그다음 Render의 프록시). 대시보드 앞에서 `X-Forwarded-For`에 값을 덧붙이는 프록시의 수입니다 |
| Health check path | `/_stcore/health` |
| Docker Command | 아래 명령 |

**Docker Command**에는 다음을 입력합니다.

```bash
/bin/sh -c 'exec python -m streamlit run src/dashboard/app.py --server.address=0.0.0.0 --server.port="$PORT" --server.headless=true'
```

셸이 Render의 `PORT` 값을 확장합니다. `0.0.0.0`에 바인딩해야 Render가 서비스로 트래픽을 전달할 수 있습니다. [Render 웹 서비스](https://render.com/docs/web-services)를 참고하십시오.

현재 [Dockerfile](../../Dockerfile.streamlit)은 `CMD ["python", "--version"]`으로 끝납니다. 명령을 덮어쓰지 않으면 컨테이너는 Python 버전을 출력하고 종료합니다. Render는 Docker Command 필드에서 `CMD`를 덮어쓰는 것을 지원합니다. [Render의 Docker](https://render.com/docs/docker)를 참고하십시오.

Streamlit의 상태 확인 엔드포인트는 `/_stcore/health`이며, 추론 API는 `/health`를 사용합니다. [Streamlit Docker 가이드](https://docs.streamlit.io/deploy/tutorials/docker)를 참고하십시오.

## 빌드와 설정의 경계

Dockerfile은 공유 의존성을 설치하고, 애플리케이션을 복사하며, Streamlit 시작 커버를 적용합니다. 모델 가중치는 내려받지 않습니다. API 모델 자격 증명과 번들 설정은 이 대시보드 서비스가 아니라 API 배포에 지정하십시오.

비공개 파일이 빌드 컨텍스트에 들어가지 않도록 하십시오. 저장소에는 Dockerfile 전용 [ignore 파일](../../Dockerfile.streamlit.dockerignore)이 있습니다. 로컬에서 빌드하기 전에 이 파일을 검토하십시오. 현재 제외 목록에는 루트 `.dockerignore`에 있는 시크릿 및 가상 환경 패턴이 모두 포함되어 있지 않습니다. Dockerfile 전용 ignore 규칙이 루트 파일보다 우선합니다. [Docker 빌드 컨텍스트 규칙](https://docs.docker.com/build/building/context/#filename-and-location)을 참고하십시오.

## 릴리스 검증

서비스가 배포된 후, 예시로 든 다음 셸 변수를 실제 서비스 URL로 바꿔 설정합니다.

```bash
export DASHBOARD_URL="https://dashboard.example.com"
export API_URL="https://api.example.com"
curl --fail --show-error "${DASHBOARD_URL}/_stcore/health"
curl --fail --show-error "${API_URL}/health"
```

그런 다음 대시보드를 열고 샘플을 불러와 분석을 실행한 뒤, 소견을 선택하여 Grad-CAM을 확인합니다. [점검 목록](testing-and-operations.ko.md)에 따라 두 언어, 영상 교체, 보고서 인쇄도 확인하십시오.

Streamlit 상태 확인이 성공했다는 것은 대시보드 프로세스가 응답한다는 뜻일 뿐입니다. 뷰어 에셋, API 연결, 모델 추론은 이것으로 검증되지 않습니다.

## 롤백

정상 동작이 확인된 대시보드 커밋을 다시 배포하고, `API_URL` 설정이 바뀌었다면 호환되는 값으로 되돌립니다. 그런 다음 상태 확인과 사용자 흐름 점검을 다시 수행하십시오. 대시보드를 롤백해도 API나 모델 번들은 롤백되지 않습니다.
