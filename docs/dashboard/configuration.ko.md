[English](configuration.md) | [한국어](configuration.ko.md)

# 대시보드 설정

## 런타임 설정

| 설정 | 용도 | 출처 |
| --- | --- | --- |
| `API_URL` | Streamlit 서버에서 접근할 수 있는 FastAPI 기본 URL | [settings.py](../../src/dashboard/settings.py) |
| `DASHBOARD_API_KEY` | API의 값과 일치하는 선택적 시크릿. API가 브라우저 세션별로 요청 한도를 따로 적용할 수 있게 합니다 | [settings.py](../../src/dashboard/settings.py) |
| `PORT` | Render가 제공하고 시작 명령이 사용하는 수신 포트 | [배포 가이드](deployment.ko.md) |
| `MAX_BYTES` | 대시보드 업로드 바이트 제한 | [settings.py](../../src/dashboard/settings.py) |
| `LABELS` | 예측 응답에 포함되어야 하는 질환 레이블 | [settings.py](../../src/dashboard/settings.py) |
| `SAMPLE_IMAGE`, `FAVICON` | 함께 제공되는 에셋의 경로 | [settings.py](../../src/dashboard/settings.py) |
| `MAX_DICOM_BYTES` | DICOM 업로드 제한 | [settings.py](../../src/dashboard/settings.py) |

`API_URL`이 설정되지 않으면 코드는 기본값 `http://localhost:8000`을 사용하며 끝의 슬래시를 제거합니다. 값이 명시적으로 비어 있으면 이 기본값을 사용하지 않습니다. Render에서는 비어 있지 않은 HTTPS 기본 URL을 설정하십시오. `localhost`는 대시보드 컨테이너 자신을 가리키게 됩니다.

대시보드는 프로세스 환경 변수를 직접 읽습니다. 로컬 `.env` 파일을 수정하는 것만으로는 대시보드에 반영되지 않습니다. Streamlit을 시작하기 전에 값을 export하거나 Render의 환경 설정에서 지정하십시오. 값을 바꾼 후에는 재시작하거나 다시 배포해야 합니다.

대시보드는 PNG와 JPEG를 `MAX_BYTES`(10 MiB)까지, DICOM을 `MAX_DICOM_BYTES`(17 MiB)까지 받습니다. DICOM 제한은 base64 인코딩 후에도 Streamlit의 브라우저 메시지 제한(25 MB) 아래에 머물도록 정해졌습니다. DICOM 영상은 API로 보내기 전에 변환되며, 필요하면 `MAX_BYTES`에 맞게 축소됩니다. API와 리버스 프록시에도 각자의 제한이 있으므로, 프런트엔드 제한만이 유일한 제약이라고 가정하지 말고 [API 설정](../api/configuration.md)을 확인하십시오.

## API 요청

예측과 Grad-CAM 요청 모두 연결 타임아웃 5초, 읽기 타임아웃 60초를 사용합니다. 이 값들은 환경 변수가 아니라 [api_client.py](../../src/dashboard/services/api_client.py)에 구현되어 있습니다. 읽기 타임아웃이 전체 실행 시간의 제한을 보장하는 것은 아닙니다. `DASHBOARD_API_KEY`가 설정되어 있으면 두 요청 모두 `X-VisionX-Key`와 `X-VisionX-Session`도 함께 보냅니다. `X-VisionX-Session`은 Streamlit 세션 상태에 보관되는 무작위 ID입니다. 키가 없으면 모든 대시보드 사용자가 대시보드 호스트의 요청 한도를 함께 사용합니다.

이 요청을 보내는 데 모델 번들, Hugging Face 다운로드 토큰, API 도메인 설정, UptimeRobot 키는 대시보드에 필요하지 않습니다. 이들은 API 배포에 속합니다. 추론은 다른 곳에서 실행되지만, 대시보드의 Dockerfile은 현재 ML 패키지를 포함한 공유 프로젝트 requirements를 설치합니다.

## 화면 및 에셋

[.streamlit/config.toml](../../.streamlit/config.toml)은 바깥쪽 Streamlit 테마를 설정합니다. 사용자 지정 뷰어에는 자체 [스타일시트](../../src/dashboard/components/viewer/viewer.css), 테마 전환, [영어/한국어 문구](../../src/dashboard/components/viewer/i18n/copy.js)가 있습니다.

컴포넌트의 글꼴, 이미지 에셋, 상대 경로는 함께 유지하십시오. 샘플은 `src/dashboard/components/viewer/assets/`에, 페이지 아이콘은 `src/dashboard/assets/`에 있습니다.

## 시작 커버

[패치 스크립트](../../scripts/patch_streamlit_loading.py)는 현재 Streamlit `1.65.0`을 필요로 합니다. Streamlit을 업그레이드할 때는 [requirements.txt](../../requirements.txt)와 함께 검토하십시오. 이 패치는 패키지 내부 템플릿을 수정하며, 쓰기 전에 버전을 확인합니다. 원래 템플릿의 백업이 있으므로 설치된 환경에서는 `--restore`로 되돌릴 수 있습니다. 다음 Docker 빌드에서는 패치가 다시 적용됩니다.
