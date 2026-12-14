[English](README.md) | [한국어](README.ko.md)

# VisionX 대시보드

저장소 루트에서 서로 다른 터미널에 `make api`와 `make dashboard`를 실행합니다. [http://localhost:8501](http://localhost:8501)을 엽니다. 호스팅된 백엔드를 사용하려면 `API_URL`을 설정하십시오. Make와 Docker Compose는 모두 `src/dashboard/app.py`를 실행합니다.

## 변경 위치

| 위치 | 역할 |
| --- | --- |
| `app.py` | 페이지 설정, 파비콘, 뷰어 시작 |
| `settings.py` | API URL, 질환 레이블, 업로드 제한, 파일 경로 |
| `state.py` | 영상 로드, 세션 상태, 예측 결과, Grad-CAM 캐시, 보고서 생성 상태 |
| `services/api_client.py` | FastAPI 요청 및 응답 처리 |
| `services/images.py` | 영상 디코딩 및 DICOM 변환 |
| `services/report.py` | PDF 보고서 생성 |
| `components/controller.py` | Streamlit 재실행 및 이벤트 전달 |
| `components/bridge.py`, `components/events.py` | 컴포넌트 이벤트 검증 및 타입이 지정된 이벤트 처리 |
| `before_upload.py` | 사용자 지정 컴포넌트를 원래의 Streamlit 식별자로 등록 |
| `components/viewer/` | 컴포넌트 템플릿, 뷰어 상호작용, 스타일시트, 글꼴 |
| `components/viewer/i18n/copy.js` | 공통 영어/한국어 번역 및 질환 레이블 |
| `assets/` | 페이지 아이콘 |
| `components/viewer/assets/` | 함께 제공되는 샘플 X선 영상 |

## 뷰어 동작

뷰어의 HTML은 등록된 컴포넌트의 일부로 Streamlit이 제공합니다. 동일한 뷰어가 시작 안내, 영상 표시, 분석, 검토를 모두 처리합니다.

브라우저는 일반적인 Streamlit 재실행 중에도 비교 구분선, 확대 및 이동, 영상 조절, 테마, 언어, 환자 정보, 검토자 판정, PDF 보고서 대화상자를 유지합니다.

PNG/JPEG는 10 MB까지, DICOM은 17 MB까지 하나를 업로드하거나 샘플을 선택합니다. **영상 분석**을 누르면 영상이 `/predict`로 전송됩니다. 결과 목록에는 14개 점수 전체와 API의 임계값 판정 결과가 표시됩니다.

업로드한 영상이 분명한 컬러 영상이면, 뷰어는 흉부 X선이 아닐 수 있다는 경고를 표시합니다. 분석은 그대로 진행됩니다. 색만 확인하므로, X선이 아닌 회색조 영상에는 경고가 나타나지 않습니다.

대시보드는 `include_heatmap=false`로 `/predict`를 호출하고, Grad-CAM은 소견별로 `/gradcam`에서 따로 가져오며, 성공한 응답은 현재 검사 동안 캐시합니다.

선택한 소견이 기준값 미만이면, 히트맵 아래에 이 히트맵은 신뢰하기 어렵다는 안내가 표시됩니다. 기준값 미만 소견의 NIH 박스 20개 중 히트맵이 소견 위치를 가리킨 것은 1개였고, 기준값 이상 소견은 10개 중 약 4개였습니다. 표본이 작습니다([Grad-CAM 위치 정확도 보고서](../../docs/results/gradcam_localization_results.md)).

예측에 실패하면 영상은 유지되고 결과는 지워집니다. Grad-CAM에 실패하면 점수는 유지되고 오버레이는 지워집니다. 영상 교체에 성공하면 검사가 초기화됩니다.

프런트엔드 런타임은 Streamlit, Requests, Pillow로 구성됩니다. 백엔드는 별도로 실행됩니다.

## DICOM

`src/api/dicom.py`는 API와 대시보드가 함께 사용하는 DICOM 리더입니다.

대시보드는 DICOM 파일을 PNG로 변환하고, 같은 변환 영상을 미리보기, 예측, Grad-CAM, PDF 보고서에 사용합니다. 변환된 검사에서는 DICOM 헤더와 원래 파일 이름이 제거됩니다.

지원하는 입력은 단일 프레임, 비압축, 그레이스케일 DICOM 영상이며, 모달리티가 CR, DX, RG, OT이거나 지정되지 않은 경우입니다.

지원하지 않는 입력은 영어/한국어 오류 메시지와 함께 거부되며, 다음을 포함합니다.

- CT, MRI 및 기타 지원하지 않는 모달리티
- 다중 프레임 영상
- 컬러 영상
- 지원하지 않는 압축
- 지원하지 않는 영상 방향
- `BurnedInAnnotation = YES`로 표시된 파일

burned-in 주석 표시가 없는 영상에 포함된 텍스트는 자동으로 감지할 수 없습니다.

## PDF 보고서

`services/report.py`는 서버에서 한국어 글꼴을 포함한 PDF 보고서를 생성합니다.

첫 페이지에는 요약이 있으며, 이어서 선택한 소견마다 한 페이지씩 추가됩니다. Grad-CAM 응답은 기존의 세션 로컬 캐시에서 가져옵니다.

확대, 밝기, 대비, 반전, 오버레이 불투명도 같은 뷰어 조절은 생성되는 보고서에 영향을 주지 않습니다.

## 문서

아키텍처, 설정, 배포, 로컬 개발, 사용자 워크플로, 테스트, 운영은 [대시보드 문서](../../docs/dashboard/README.ko.md)를 참고하십시오.
