# VisionX Documentation Translation Style Guide

## 1. Purpose

This guide ensures that all Korean documentation follows the same terminology, writing style, formatting, and technical conventions, regardless of who translates it.

The English documentation is the source of truth. Korean translations should preserve the original meaning and technical accuracy.

## 2. Writing Style

- Use professional, natural Korean appropriate for software engineering and technical documentation.
- Use **합니다체 (-습니다 / -ㅂ니다)** consistently in explanatory sentences.
- Use concise, direct sentences. Avoid unnecessarily complicated expressions.
- Prefer natural Korean technical writing over literal word-for-word translation.
- Use consistent terminology throughout all documents.
- Do not add, remove, or reinterpret technical information.
- Avoid conversational expressions, slang, excessive honorifics, and promotional language.

**Example**

English:
"The API processes an uploaded chest X-ray and returns prediction scores for 14 findings."

Preferred:
"API는 업로드된 흉부 X선 영상을 처리하고 14개 소견에 대한 예측 점수를 반환합니다."

Avoid:
"API가 업로드된 흉부 X-ray를 처리해서 14개 질병의 예측 결과를 돌려줍니다."

## 3. Standard Terminology

| English | Korean |
|---|---|
| Chest X-ray | 흉부 X선 영상 |
| Finding | 소견 |
| Disease | 질환 |
| Multi-label classification | 다중 레이블 분류 |
| Model | 모델 |
| Prediction | 예측 |
| Prediction score | 예측 점수 |
| Inference | 추론 |
| Training | 학습 |
| Evaluation | 평가 |
| Validation | 검증 |
| Dataset | 데이터셋 |
| Patient-wise split | 환자 단위 데이터 분할 |
| Preprocessing | 전처리 |
| Threshold | 임계값 |
| Cutoff (per-finding decision threshold shown in the viewer) | 기준값 |
| Flag / flagged (score meets the cutoff) | 표시 / 표시된 |
| Heatmap | 히트맵 |
| Operating point | 운영점 |
| Subgroup | 하위 집단 |
| Domain shift | 도메인 시프트 |
| Shortcut learning | 지름길 학습 |
| Sensitivity | 민감도 |
| Specificity | 특이도 |
| Calibration | 확률 보정 |
| Ensemble | 앙상블 |
| Deployment | 배포 |
| Workflow | 워크플로 |
| Continuous integration | 지속적 통합(CI) |
| Continuous deployment | 지속적 배포(CD) |
| Repository | 저장소 |
| Pull request | 풀 리퀘스트(PR) |
| Branch | 브랜치 |
| Dashboard | 대시보드 |
| User interface | 사용자 인터페이스(UI) |
| Grad-CAM | Grad-CAM |
| AUROC / AUPRC | AUROC / AUPRC |
| DenseNet / EfficientNet | DenseNet / EfficientNet |

Use the preferred translations consistently. If a technical term is missing, agree on its translation before introducing a new variation.

## 4. Terms That Must Remain in English

Do not translate:

- Model and architecture names
- Dataset names (NIH ChestX-ray14, CheXpert)
- Framework and service names (FastAPI, Streamlit, PyTorch, Docker, Caddy)
- API endpoints (`/predict`, `/health`, `/gradcam`)
- Environment variables and configuration keys
- File paths, filenames, and directory names
- CLI commands and code snippets
- GitHub Actions workflow identifiers
- Metrics abbreviations (AUROC, AUPRC)

For technical concepts, Korean explanations can be provided on first mention when useful.

## 5. Markdown Formatting

Each translation must preserve the English document's structure.

- Preserve heading hierarchy (`#`, `##`, `###`).
- Keep tables, lists, code blocks, and diagrams.
- Preserve executable commands exactly.
- Maintain working links and relative paths.
- Translate explanatory comments or captions when appropriate, but never modify code behavior.
- Keep technical examples consistent with the English original.

## 6. File Naming and Navigation

Every English document must have a corresponding Korean translation.

| English | Korean |
|---|---|
| `README.md` | `README.ko.md` |
| `deployment.md` | `deployment.ko.md` |
| `task-creation.md` | `task-creation.ko.md` |

Keep translated files in the same directories as their English counterparts.

At the top of each English document, add:

`[English](README.md) | [한국어](README.ko.md)`

At the top of each Korean document, use the same links.

Adjust filenames to match the actual document.

## 7. Medical and Technical Accuracy

VisionX is a computer-aided analysis system. Translations must not imply that model outputs constitute confirmed medical diagnoses.

- Distinguish prediction scores from probabilities of confirmed disease.
- Distinguish threshold-based flags from clinical diagnoses.
- Preserve metric definitions and evaluation limitations.
- Do not change model performance results, thresholds, or numerical values.
- Do not exaggerate clinical effectiveness.

## 8. Translation Review Checklist

Before submitting a pull request:

- [ ] Korean uses consistent 합니다체.
- [ ] Terminology matches this guide.
- [ ] Meaning matches the English source.
- [ ] No technical information was invented or omitted.
- [ ] All code, commands, paths, and identifiers remain accurate.
- [ ] Markdown formatting and links work correctly.
- [ ] English and Korean documents link to each other.
- [ ] All assigned documents have been translated.
- [ ] Translation has been checked for awkward phrasing and technical inaccuracies.

## 9. Maintenance

English documentation remains the source of truth.

When English documentation changes, the corresponding Korean translation should be reviewed and updated.

Terminology changes must be reflected in this guide and applied consistently across the documentation.