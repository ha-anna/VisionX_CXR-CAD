[English](local-development.md) | [한국어](local-development.ko.md)

# 대시보드 로컬 개발

모든 명령은 저장소 루트에서 실행합니다. [Dockerfile.streamlit](../../Dockerfile.streamlit)과 동일하게 Python 3.11을 사용하며, API는 이미 실행 중이어야 합니다.

## 설치 및 시작

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
export API_URL="https://api.example.com"
make dashboard
```

실제 API 기본 URL을 사용하십시오. `http://localhost:8501`을 엽니다. Make 타깃은 다음 명령을 실행합니다.

```bash
python -m streamlit run src/dashboard/app.py --server.address=0.0.0.0 --server.port=8501
```

프로젝트 requirements에는 Streamlit뿐 아니라 백엔드 및 ML 의존성도 포함되어 있습니다. 이 환경은 프런트엔드 전용 최소 의존성이 아니라 저장소 전체가 공유하는 환경입니다.

로컬 API를 사용하려면 [API 가이드](../api/README.ko.md)에 따라 모델 번들을 설정하고, 다른 터미널에서 `make api`를 실행한 다음 `API_URL=http://localhost:8000`으로 대시보드를 시작합니다. 대시보드 설정만으로는 모델 아티팩트가 준비되지 않습니다.

## Docker로 API와 대시보드 함께 실행

원격 API 없이 둘 다 로컬에서 실행하려면, 모델 번들을 한 번 내려받은 뒤 저장소 루트에서 Compose를 시작합니다(Docker Desktop이 실행 중이어야 합니다).

```bash
make download-models
make docker-up
```

`http://localhost:8501`을 엽니다. 대시보드는 `http://api:8000`의 로컬 API를 호출합니다. 둘 다 중지하려면 `make docker-down`을 실행합니다. Dev Container도 같은 포트(8000, 8501)를 포워딩하므로, `make docker-up`을 실행하기 전에 Dev Container를 닫거나 해당 포트의 포워딩을 중지하십시오.

## Docker 시작 커버와 동일하게 맞추기

로컬 Make 타깃은 시작 커버 패치를 실행하지 않습니다. 호환되는 설치 환경에서 해당 레이어를 재현하려면 다음을 실행합니다.

```bash
python scripts/patch_streamlit_loading.py
```

패치 후 대시보드를 다시 실행합니다. 설치된 원래 템플릿으로 되돌리려면 다음을 실행합니다.

```bash
python scripts/patch_streamlit_loading.py --restore
```

이 패치는 [설정](configuration.ko.md)에 기재된 Streamlit 버전에 맞춰져 있습니다.

## 변경 사항 검증

저장소 점검을 위해 `make lint`, `make format-check`, `make test`를 실행합니다. 뷰어를 변경한 경우에는 [수동 대시보드 점검 목록](testing-and-operations.ko.md)을 완료하십시오. 백엔드 단위 테스트로는 사용자 지정 컴포넌트의 브라우저 동작을 검증할 수 없습니다.
