# VisionX API

[English](README.md) | [한국어](README.ko.md)

VisionX는 학술용 흉부 X-레이 분석 프로토타입입니다. FastAPI는 다중 레이블 예측 및 특정 소견별 Grad-CAM 결과를 별도의 Streamlit 뷰어에 제공합니다. 출력 결과는 임상적 진단이 아니므로 개인을 식별할 수 있는 환자 이미지를 제출하지 마세요.

![시스템 아키텍처](assets/architecture.svg)

## 문서

| 가이드 | 내용 |
|---|---|
| [아키텍처](architecture.ko.md) | 런타임 및 요청 수명 주기 |
| [엔드포인트](endpoints.ko.md) | HTTP 명세 및 오류 |
| [모델 관리](model-management.ko.md) | 아티팩트 및 추론 |
| [설정](configuration.ko.md) | 환경 설정 및 시크릿 |
| [배포](deployment.ko.md) | 프로덕션 CI/CD |
| [보안](security.ko.md) | 보안 제어 및 제한 사항 |
| [테스트](testing.ko.md) | 검증 항목 및 이전 기록 결과 |
| [운영](operations.ko.md) | 모니터링 및 복구 |

## 빠른 확인

`API_URL`을 사용 환경의 기본 URL(후행 슬래시 제외)로 설정한 후 다음을 실행하세요:

```bash
export API_URL=[https://api.example.com](https://api.example.com)
curl --fail "${API_URL}/health"
```

대화형 API 레퍼런스: `${API_URL}/docs`; OpenAPI: `${API_URL}/openapi.json`.

명령어 실행을 위한 사전 요구 사항은 [설정](configuration.ko.md)을 참조하세요. 다이어그램은 독립 실행형 SVG 파일입니다. DOT 파일은 논리적 그래프 구조를 보존하며, [render_diagrams.py](assets/render_diagrams.py)는 새롭게 디자인된 SVG 레이아웃을 정의합니다. Graphviz로 다시 생성하면 해당 디자인이 재현되지 않습니다.

저장소 루트에서 디자인된 SVG 파일을 다시 빌드하려면 다음을 실행하세요:

```bash
python3 docs/api/assets/render_diagrams.py
```

다이어그램의 기술적 내용을 변경할 때는 DOT 그래프와 Python 레이아웃 정의를 함께 업데이트하세요. [대시보드 가이드](../dashboard/README.ko.md) 및 [배포 개요](../deployment.ko.md)도 함께 참조하세요.