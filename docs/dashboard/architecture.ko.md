[English](architecture.md) | [한국어](architecture.ko.md)

# 대시보드 아키텍처

Streamlit이 페이지와 Python 세션 상태를 관리합니다. 등록된 사용자 지정 컴포넌트가 그 페이지 안에서 대화형 HTML, CSS, JavaScript 뷰어를 제공합니다. Python은 별도로 배포된 API에 예측 및 Grad-CAM 요청을 보냅니다.

```mermaid
flowchart TD
    B[브라우저 뷰어] <-->|컴포넌트 이벤트와 렌더링된 상태| S[Render의 Streamlit]
    S <-->|HTTPS: predict 및 gradcam| A[VPS의 FastAPI]
    A --> M[모델 추론]
```

브라우저는 추론 API를 직접 호출하지 않습니다. 브라우저 측 샘플 사전 로드는 컴포넌트 자체 에셋에 들어 있는 샘플을 가져옵니다.

## 소스별 역할

| 소스 | 역할 |
| --- | --- |
| [app.py](../../src/dashboard/app.py) | 페이지 제목, 파비콘, 뷰어 시작 |
| [settings.py](../../src/dashboard/settings.py) | API URL, 레이블, 업로드 제한, 에셋 경로 |
| [before_upload.py](../../src/dashboard/before_upload.py) | 사용자 지정 컴포넌트 등록 |
| [controller.py](../../src/dashboard/components/controller.py) | 이벤트 전달, 재실행(rerun)에 걸친 대기 작업 진행 |
| [bridge.py](../../src/dashboard/components/bridge.py) | 컴포넌트 메시지 검증, 중복 이벤트 ID 무시 |
| [events.py](../../src/dashboard/components/events.py) | 타입이 지정된 영상, 소견, 업로드 문제 이벤트 |
| [state.py](../../src/dashboard/state.py) | 영상 교체, 예측 상태, 검사별 Grad-CAM 캐시 |
| [api_client.py](../../src/dashboard/services/api_client.py) | HTTP 요청 및 응답 정규화 |
| [images.py](../../src/dashboard/services/images.py) | Pillow 영상 디코딩 |
| [뷰어 디렉터리](../../src/dashboard/components/viewer/) | UI, 상호작용, 글꼴, 샘플, 이중 언어 문구 |

컴포넌트 식별자 `before_upload.visionx_before_upload`는 바꾸지 마십시오. 시작 커버와 레이아웃 규칙도 이 식별자를 참조합니다.

## 영상 및 예측 수명 주기

1. 브라우저가 업로드된 파일을 읽어 컴포넌트 이벤트에 Base64로 담아 보냅니다. 브리지는 파일 확장자, 인코딩된 크기, 디코딩된 크기, 이벤트 ID를 확인합니다.
2. Python이 디코딩하기 전에 영상 크기를 API의 제한(한 변 8192 px, 16 MP)과 비교한 뒤, 새 영상 ID를 만들고, 이전 Grad-CAM 캐시를 지우고, 원본 업로드 바이트를 세션 상태에 저장합니다. 브라우저에는 업로드 파일이 2048 px 이하이고 2 MB 이하이면 그 파일 자체를, 그렇지 않으면 2048 px 이하의 JPEG 미리보기를 전달합니다. 미리보기를 포함한 화면 데이터는 재실행할 때마다 다시 전송됩니다. API와 PDF 보고서는 항상 원본을 사용합니다. 잘못된 교체 영상은 현재 검사를 그대로 두고 업로드 문제를 표시합니다.
3. **영상 분석**을 누르면 단계가 `analyzing`으로 바뀝니다. Python이 `/predict`를 실행하기 전에 재실행이 이 상태를 먼저 렌더링합니다.
4. `/predict`는 Top-1 Grad-CAM 오버레이도 함께 계산하여 반환합니다. API 클라이언트는 이 필드를 읽지만, 대시보드 상태는 이를 표시하거나 캐시하지 않습니다. API 클라이언트는 응답을 정규화합니다. 점수에는 설정된 14개 레이블이 정확히 들어 있어야 하며, 값은 0과 1 사이의 유한한 숫자여야 합니다. 검출된 소견의 이름과 Top-1 레이블도 검증합니다.
5. 분석에 성공하면 단계가 `done`으로 바뀝니다. 임계값 검출 결과는 `thresholds_applied`가 true일 때만 사용합니다. 그렇지 않으면 대시보드는 임계값 검출이라고 하지 않고 Top-1 레이블을 선택합니다.
6. 임계값 검출 결과가 있으면, 점수가 가장 높은 검출 소견에 대해 `/gradcam` 요청을 시작합니다. 이후 소견을 선택할 때마다 해당 소견의 맵을 요청합니다. 없는 맵은 사용할 수 없음으로 캐시되며, 요청 오류는 다시 시도할 수 있는 상태로 남습니다. `/predict`가 이미 오버레이를 계산했으므로, 이 별도 요청에서 Grad-CAM이 한 번 더 계산될 수 있습니다.

분석 및 소견 선택 이벤트는 현재 영상 ID와 일치해야 합니다. 이전 검사의 동작이 교체된 새 영상에 적용되는 것을 막기 위해서입니다.

## 실패 시 동작

예측에 실패하면 업로드한 영상은 유지하지만 예측 결과는 지우고 분석 오류를 표시합니다. Grad-CAM에 실패하면 예측 점수는 유지하고 오버레이를 지운 뒤 맵 오류를 표시합니다. 잘못된 교체 업로드는 현재 검사를 그대로 둡니다. 이들은 서로 다른 전환이며, 모든 실패 후에 결과가 항상 유지되는 것은 아닙니다.

## 상태 및 영속성

Python은 업로드, 렌더링된 검사 상태, 소견별 맵 캐시를 `st.session_state`에 보관합니다. 영상 교체에 성공하면 검사와 맵 캐시가 초기화됩니다. 브라우저는 보기 설정, 언어, 테마, 검토 판정, 선택 입력한 검사 정보를 컴포넌트 상태에 보관합니다. 이것은 환자 기록을 저장하는 시스템이 아니므로, 새로 고침, 컴포넌트 재마운트, 재연결, 서비스 배포 후에도 유지될 것이라고 기대하지 마십시오.

API 요청 함수는 영상 데이터를 보내며, Grad-CAM의 경우 소견 이름도 보냅니다. 브라우저에 입력한 검사 정보나 검토자 판정은 보내지 않습니다. 인쇄 내보내기는 브라우저의 인쇄 대화상자를 사용합니다.

## 시작 및 샘플 로드

Docker 빌드는 고정된 Streamlit 버전에 [시작 커버 패치](../../scripts/patch_streamlit_loading.py)를 실행합니다. 바깥쪽 커버는 등록된 뷰어 iframe이 보내는 동일 출처 `visionx:viewer-ready` 메시지를 기다립니다. 시작이 지연되면 **Show application** 대체 버튼이 나타납니다.

뷰어도 자체 시작 과정을 조율하며, 준비가 끝나면 함께 제공되는 샘플을 미리 불러옵니다. 샘플 등록과 모델 분석은 별개의 동작입니다. 로딩 표시는 사용자에게 주는 피드백을 개선할 뿐, API 추론 시간을 줄이지는 않습니다.
