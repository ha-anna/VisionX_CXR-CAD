[English](README.md) | [한국어](README.ko.md)

# VisionX Streamlit 대시보드

대시보드에서는 사용자가 흉부 X선 영상을 업로드하고, FastAPI에 분석을 요청하고, 소견별 Grad-CAM을 확인하고, 검토 보고서를 인쇄할 수 있습니다. 대시보드는 Render에서 별도의 Streamlit 서비스로 실행되며, 모델 로드와 추론은 API가 담당합니다.

VisionX는 교육 및 연구용 프로토타입이며 임상 진단 시스템이 아닙니다. 시연에는 기본으로 제공되는 샘플 영상이나 비식별화된 테스트 영상을 사용하십시오.

## 가이드

| 가이드 | 내용 |
| --- | --- |
| [아키텍처](architecture.ko.md) | 사용자 지정 컴포넌트, 이벤트 처리, 상태 및 API 연동 |
| [설정](configuration.ko.md) | API URL, 업로드 제한, 에셋, 시작 커버 |
| [로컬 개발](local-development.ko.md) | 기존 API에 연결하여 대시보드 실행 |
| [Render 배포](deployment.ko.md) | Docker 설정, 시작 명령, 헬스 체크 |
| [사용자 워크플로](user-workflow.ko.md) | 업로드, 분석, 확인, 교체, 인쇄 |
| [설계 결정](design.ko.md) | 재설계 목표, 화면, 점수·기준값·표시를 보여 주는 방식, 구현된 것과 계획된 것 |
| [테스트 및 운영](testing-and-operations.ko.md) | 수동 점검, 문제 해결, 업그레이드 시 고려 사항 |

## 빠른 시작

프로젝트 의존성을 설치한 후, 저장소 루트에서 다음을 실행합니다.

```bash
export API_URL="https://api.example.com"
make dashboard
```

예시 URL을 사용 중인 API의 기본 URL로 바꾼 다음 `http://localhost:8501`을 엽니다. `API_URL`은 Streamlit 프로세스가 읽는 값이며, 대시보드의 공개 URL이 아닙니다. 설정 방법은 [로컬 개발](local-development.ko.md)을 참고하십시오.

## 소스 진입점

- [애플리케이션 진입점](../../src/dashboard/app.py)
- [소스 디렉터리 안내](../../src/dashboard/README.ko.md)
- [Dockerfile](../../Dockerfile.streamlit)
- [API 문서](../api/README.ko.md)
- [배포 개요](../deployment.ko.md)
