[English](documentation-status.md) | [한국어](documentation-status.ko.md)

# 문서 현황

저장소의 모든 Markdown 문서와 담당 영역, 한국어 번역 상태를 정리한 체크리스트입니다. 영어 문서가 기준이며, 각 한국어 번역은 영어 파일과 같은 폴더에 `.ko.md` 접미사를 붙여 둡니다. 두 문서를 동기화하는 방법은 [GitHub 워크플로 안내서](github-workflow/README.ko.md#영어-문서와-한국어-문서의-동기화)에, 사용할 용어는 [번역 스타일 가이드](translation-style-guide.md)(영문)에 있습니다.

마지막 확인: 2026년 12월 14일, PR #161과 PR #177이 병합된 `main` 기준.

## 담당 영역

| 영역 | Issue | 담당자 | 범위 |
| --- | --- | --- | --- |
| 프로젝트와 기여 안내서 | #103 | Madina1727 | 루트 README, 문서 목차, GitHub 워크플로, 요구사항 체크리스트, 테스트 기록, `tests/`, `scripts/`, `samples/`의 짧은 README, 이 체크리스트 |
| API와 배포 | #100 | dkapro | `docs/api/`, `docs/deployment.md`, `src/api/`와 `deploy/`의 README(아직 없음) |
| 모델, 데이터셋, 평가 | #101 | bimoonity | `docs/dataset/`, `docs/evaluation-pipeline.md`, `docs/model-evaluation-results.md`, `docs/performance/README.md`, `configs/`, `data/`, `models/`, `notebooks/`의 README |
| 대시보드 | #102(완료) | likamuradovna | `docs/dashboard/`, `src/dashboard/README.md` |

## 상태

| 상태 | 의미 |
| --- | --- |
| 번역 완료 | `.ko.md` 파일이 `main`(또는 이 브랜치)에 있고, 두 파일 모두 언어 선택 줄이 있음 |
| 시작 전 | 아직 번역이 없음 |
| 번역하지 않음 | 의도적으로 영어로 유지: 과거 기록, 생성된 보고서, 번역 스타일 가이드 |
| 번역하지 않음, 담당 확인 필요 | 네 영역 밖의 문서로, 담당자와 번역 필요 여부를 아직 정해야 함 |

## 문서

### 저장소 README

| 파일 | 한국어 | 담당 영역 | 상태 | 비고 |
| --- | --- | --- | --- | --- |
| [`README.md`](../README.md) | [`README.ko.md`](../README.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |
| [`configs/README.md`](../configs/README.md) | [`README.ko.md`](../configs/README.ko.md) | 모델, 데이터셋, 평가(#101, bimoonity) | 번역 완료 |  |
| [`data/README.md`](../data/README.md) | [`README.ko.md`](../data/README.ko.md) | 모델, 데이터셋, 평가(#101, bimoonity) | 번역 완료 |  |
| [`models/README.md`](../models/README.md) | [`README.ko.md`](../models/README.ko.md) | 모델, 데이터셋, 평가(#101, bimoonity) | 번역 완료 |  |
| [`notebooks/README.md`](../notebooks/README.md) | [`README.ko.md`](../notebooks/README.ko.md) | 모델, 데이터셋, 평가(#101, bimoonity) | 번역 완료 |  |
| [`samples/README.md`](../samples/README.md) | [`README.ko.md`](../samples/README.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |
| [`scripts/README.md`](../scripts/README.md) | [`README.ko.md`](../scripts/README.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |
| [`src/dashboard/README.md`](../src/dashboard/README.md) | [`README.ko.md`](../src/dashboard/README.ko.md) | 대시보드(#102, likamuradovna) | 번역 완료 |  |
| [`tests/README.md`](../tests/README.md) | [`README.ko.md`](../tests/README.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |

### 프로젝트 문서

| 파일 | 한국어 | 담당 영역 | 상태 | 비고 |
| --- | --- | --- | --- | --- |
| [`docs/README.md`](README.md) | [`README.ko.md`](README.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 | 문서 목차 |
| [`docs/documentation-status.md`](documentation-status.md) | [`documentation-status.ko.md`](documentation-status.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 | 이 체크리스트 |
| [`docs/requirements-checklist.md`](requirements-checklist.md) | [`requirements-checklist.ko.md`](requirements-checklist.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |
| [`docs/requirements-audit.md`](requirements-audit.md) | - | 프로젝트와 기여 안내서(#103, Madina1727) | 번역하지 않음 | 12월 4일의 기록 |
| [`docs/translation-style-guide.md`](translation-style-guide.md) | - | 프로젝트와 기여 안내서(#103, Madina1727) | 번역하지 않음 | 번역자용 안내서 |
| [`docs/testing/dashboard-verification.md`](testing/dashboard-verification.md) | [`dashboard-verification.ko.md`](testing/dashboard-verification.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |
| [`docs/testing/pipeline-checks.md`](testing/pipeline-checks.md) | [`pipeline-checks.ko.md`](testing/pipeline-checks.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |

### GitHub 워크플로

| 파일 | 한국어 | 담당 영역 | 상태 | 비고 |
| --- | --- | --- | --- | --- |
| [`docs/github-workflow/README.md`](github-workflow/README.md) | [`README.ko.md`](github-workflow/README.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |
| [`docs/github-workflow/branch-updates-and-conflict-resolution.md`](github-workflow/branch-updates-and-conflict-resolution.md) | [`branch-updates-and-conflict-resolution.ko.md`](github-workflow/branch-updates-and-conflict-resolution.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |
| [`docs/github-workflow/branches-and-pull-requests.md`](github-workflow/branches-and-pull-requests.md) | [`branches-and-pull-requests.ko.md`](github-workflow/branches-and-pull-requests.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |
| [`docs/github-workflow/commit-style.md`](github-workflow/commit-style.md) | [`commit-style.ko.md`](github-workflow/commit-style.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |
| [`docs/github-workflow/pull-request-review-process.md`](github-workflow/pull-request-review-process.md) | [`pull-request-review-process.ko.md`](github-workflow/pull-request-review-process.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |
| [`docs/github-workflow/task-creation.md`](github-workflow/task-creation.md) | [`task-creation.ko.md`](github-workflow/task-creation.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |
| [`docs/github-workflow/task-template.md`](github-workflow/task-template.md) | [`task-template.ko.md`](github-workflow/task-template.ko.md) | 프로젝트와 기여 안내서(#103, Madina1727) | 번역 완료 |  |

### API와 배포

| 파일 | 한국어 | 담당 영역 | 상태 | 비고 |
| --- | --- | --- | --- | --- |
| [`docs/deployment.md`](deployment.md) | [`deployment.ko.md`](deployment.ko.md) | API와 배포(#100, dkapro) | 번역 완료 |  |
| [`docs/api/README.md`](api/README.md) | [`README.ko.md`](api/README.ko.md) | API와 배포(#100, dkapro) | 번역 완료 |  |
| [`docs/api/architecture.md`](api/architecture.md) | [`architecture.ko.md`](api/architecture.ko.md) | API와 배포(#100, dkapro) | 번역 완료 |  |
| [`docs/api/configuration.md`](api/configuration.md) | [`configuration.ko.md`](api/configuration.ko.md) | API와 배포(#100, dkapro) | 번역 완료 |  |
| [`docs/api/deployment.md`](api/deployment.md) | [`deployment.ko.md`](api/deployment.ko.md) | API와 배포(#100, dkapro) | 번역 완료 |  |
| [`docs/api/endpoints.md`](api/endpoints.md) | [`endpoints.ko.md`](api/endpoints.ko.md) | API와 배포(#100, dkapro) | 번역 완료 |  |
| [`docs/api/model-management.md`](api/model-management.md) | [`model-management.ko.md`](api/model-management.ko.md) | API와 배포(#100, dkapro) | 번역 완료 |  |
| [`docs/api/operations.md`](api/operations.md) | [`operations.ko.md`](api/operations.ko.md) | API와 배포(#100, dkapro) | 번역 완료 |  |
| [`docs/api/security.md`](api/security.md) | [`security.ko.md`](api/security.ko.md) | API와 배포(#100, dkapro) | 번역 완료 |  |
| [`docs/api/testing.md`](api/testing.md) | [`testing.ko.md`](api/testing.ko.md) | API와 배포(#100, dkapro) | 번역 완료 |  |
| [`docs/huggingface/README.md`](huggingface/README.md) | - | API와 배포(#100, dkapro) | 번역하지 않음, 담당 확인 필요 | Hugging Face 모델 카드. 파일이 YAML 메타데이터로 시작하므로 언어 선택 줄을 첫 줄에 둘 수 없음 |
| [`docs/legacy/render-api-deployment.md`](legacy/render-api-deployment.md) | - | API와 배포(#100, dkapro) | 번역하지 않음 | 과거 참고 자료 |

### 모델, 데이터셋, 평가

| 파일 | 한국어 | 담당 영역 | 상태 | 비고 |
| --- | --- | --- | --- | --- |
| [`docs/dataset/nih-chestxray14.md`](dataset/nih-chestxray14.md) | [`nih-chestxray14.ko.md`](dataset/nih-chestxray14.ko.md) | 모델, 데이터셋, 평가(#101, bimoonity) | 번역 완료 |  |
| [`docs/dataset/preprocessing.md`](dataset/preprocessing.md) | [`preprocessing.ko.md`](dataset/preprocessing.ko.md) | 모델, 데이터셋, 평가(#101, bimoonity) | 번역 완료 |  |
| [`docs/evaluation-pipeline.md`](evaluation-pipeline.md) | [`evaluation-pipeline.ko.md`](evaluation-pipeline.ko.md) | 모델, 데이터셋, 평가(#101, bimoonity) | 번역 완료 |  |
| [`docs/model-evaluation-results.md`](model-evaluation-results.md) | [`model-evaluation-results.ko.md`](model-evaluation-results.ko.md) | 모델, 데이터셋, 평가(#101, bimoonity) | 번역 완료 |  |
| [`docs/performance/README.md`](performance/README.md) | [`README.ko.md`](performance/README.ko.md) | 모델, 데이터셋, 평가(#101, bimoonity) | 번역 완료 | 벤치마크 안내서 |
| [`docs/performance/2026-12-05_03-03-33_43cb2c5.md`](performance/2026-12-05_03-03-33_43cb2c5.md) | - | 모델, 데이터셋, 평가(#101, bimoonity) | 번역하지 않음 | 생성된 벤치마크 보고서 |
| [`docs/results/resolution_clahe_results.md`](results/resolution_clahe_results.md) | - | 모델, 데이터셋, 평가(#101, bimoonity) | 번역하지 않음 | 생성된 실험 결과 |
| [`docs/results/gradcam_localization_results.md`](results/gradcam_localization_results.md) | - | 모델, 데이터셋, 평가(#101, bimoonity) | 번역하지 않음 | 생성된 Grad-CAM 위치 정확도 결과 |

### 대시보드

| 파일 | 한국어 | 담당 영역 | 상태 | 비고 |
| --- | --- | --- | --- | --- |
| [`docs/dashboard/README.md`](dashboard/README.md) | [`README.ko.md`](dashboard/README.ko.md) | 대시보드(#102, likamuradovna) | 번역 완료 |  |
| [`docs/dashboard/architecture.md`](dashboard/architecture.md) | [`architecture.ko.md`](dashboard/architecture.ko.md) | 대시보드(#102, likamuradovna) | 번역 완료 |  |
| [`docs/dashboard/configuration.md`](dashboard/configuration.md) | [`configuration.ko.md`](dashboard/configuration.ko.md) | 대시보드(#102, likamuradovna) | 번역 완료 |  |
| [`docs/dashboard/deployment.md`](dashboard/deployment.md) | [`deployment.ko.md`](dashboard/deployment.ko.md) | 대시보드(#102, likamuradovna) | 번역 완료 |  |
| [`docs/dashboard/design.md`](dashboard/design.md) | [`design.ko.md`](dashboard/design.ko.md) | 대시보드(#102, likamuradovna) | 번역 완료 |  |
| [`docs/dashboard/local-development.md`](dashboard/local-development.md) | [`local-development.ko.md`](dashboard/local-development.ko.md) | 대시보드(#102, likamuradovna) | 번역 완료 |  |
| [`docs/dashboard/testing-and-operations.md`](dashboard/testing-and-operations.md) | [`testing-and-operations.ko.md`](dashboard/testing-and-operations.ko.md) | 대시보드(#102, likamuradovna) | 번역 완료 |  |
| [`docs/dashboard/user-workflow.md`](dashboard/user-workflow.md) | [`user-workflow.ko.md`](dashboard/user-workflow.ko.md) | 대시보드(#102, likamuradovna) | 번역 완료 |  |

## 합계

영어 문서 51개: 번역 완료 44개, 의도적으로 번역하지 않음 6개, 담당 확인 필요 1개.

문서를 추가하거나 번역하거나 삭제하면 영어와 한국어 체크리스트 모두에서 해당 행을 업데이트하십시오.
