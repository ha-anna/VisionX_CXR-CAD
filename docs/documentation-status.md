[English](documentation-status.md) | [한국어](documentation-status.ko.md)

# Documentation status

Every Markdown document in the repository, its owner area and the status of its Korean translation. English is the source of truth; each Korean translation sits beside its English file with the `.ko.md` suffix. How to keep the two in sync is described in the [GitHub workflow guide](github-workflow/README.md#keeping-english-and-korean-documentation-in-sync), and the terms to use are in the [translation style guide](translation-style-guide.md).

Last checked: December 14, 2026, against `main` with PR #161 and PR #177 merged.

## Owner areas

| Area | Issue | Owner | Covers |
| --- | --- | --- | --- |
| Project and contribution guides | #103 | Madina1727 | Root README, documentation index, GitHub workflow, requirements checklist, test records, short READMEs under `tests/`, `scripts/` and `samples/`, this checklist |
| API and deployment | #100 | dkapro | `docs/api/`, `docs/deployment.md`, READMEs under `src/api/` and `deploy/` (there are none yet) |
| Model, dataset and evaluation | #101 | bimoonity | `docs/dataset/`, `docs/evaluation-pipeline.md`, `docs/model-evaluation-results.md`, `docs/performance/README.md`, READMEs under `configs/`, `data/`, `models/` and `notebooks/` |
| Dashboard | #102 (closed) | likamuradovna | `docs/dashboard/`, `src/dashboard/README.md` |

## Statuses

| Status | Meaning |
| --- | --- |
| Translated | The `.ko.md` file is on `main` (or on this branch), and both files have the language selector |
| Not started | No translation exists yet |
| Not translated | Kept in English on purpose: historical records, generated reports and the translation style guide |
| Not translated; owner to confirm | Outside the four areas; the owner and whether it needs a translation still have to be agreed |

## Documents

### Repository READMEs

| File | Korean | Owner area | Status | Notes |
| --- | --- | --- | --- | --- |
| [`README.md`](../README.md) | [`README.ko.md`](../README.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |
| [`configs/README.md`](../configs/README.md) | [`README.ko.md`](../configs/README.ko.md) | Model, dataset and evaluation (#101, bimoonity) | Translated |  |
| [`data/README.md`](../data/README.md) | [`README.ko.md`](../data/README.ko.md) | Model, dataset and evaluation (#101, bimoonity) | Translated |  |
| [`models/README.md`](../models/README.md) | [`README.ko.md`](../models/README.ko.md) | Model, dataset and evaluation (#101, bimoonity) | Translated |  |
| [`notebooks/README.md`](../notebooks/README.md) | [`README.ko.md`](../notebooks/README.ko.md) | Model, dataset and evaluation (#101, bimoonity) | Translated |  |
| [`samples/README.md`](../samples/README.md) | [`README.ko.md`](../samples/README.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |
| [`scripts/README.md`](../scripts/README.md) | [`README.ko.md`](../scripts/README.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |
| [`src/dashboard/README.md`](../src/dashboard/README.md) | [`README.ko.md`](../src/dashboard/README.ko.md) | Dashboard (#102, likamuradovna) | Translated |  |
| [`tests/README.md`](../tests/README.md) | [`README.ko.md`](../tests/README.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |

### Project documents

| File | Korean | Owner area | Status | Notes |
| --- | --- | --- | --- | --- |
| [`docs/README.md`](README.md) | [`README.ko.md`](README.ko.md) | Project and contribution guides (#103, Madina1727) | Translated | Documentation index |
| [`docs/documentation-status.md`](documentation-status.md) | [`documentation-status.ko.md`](documentation-status.ko.md) | Project and contribution guides (#103, Madina1727) | Translated | This checklist |
| [`docs/requirements-checklist.md`](requirements-checklist.md) | [`requirements-checklist.ko.md`](requirements-checklist.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |
| [`docs/requirements-audit.md`](requirements-audit.md) | - | Project and contribution guides (#103, Madina1727) | Not translated | Historical record of December 4 |
| [`docs/translation-style-guide.md`](translation-style-guide.md) | - | Project and contribution guides (#103, Madina1727) | Not translated | Guide for translators |
| [`docs/testing/dashboard-verification.md`](testing/dashboard-verification.md) | [`dashboard-verification.ko.md`](testing/dashboard-verification.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |
| [`docs/testing/pipeline-checks.md`](testing/pipeline-checks.md) | [`pipeline-checks.ko.md`](testing/pipeline-checks.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |

### GitHub workflow

| File | Korean | Owner area | Status | Notes |
| --- | --- | --- | --- | --- |
| [`docs/github-workflow/README.md`](github-workflow/README.md) | [`README.ko.md`](github-workflow/README.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |
| [`docs/github-workflow/branch-updates-and-conflict-resolution.md`](github-workflow/branch-updates-and-conflict-resolution.md) | [`branch-updates-and-conflict-resolution.ko.md`](github-workflow/branch-updates-and-conflict-resolution.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |
| [`docs/github-workflow/branches-and-pull-requests.md`](github-workflow/branches-and-pull-requests.md) | [`branches-and-pull-requests.ko.md`](github-workflow/branches-and-pull-requests.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |
| [`docs/github-workflow/commit-style.md`](github-workflow/commit-style.md) | [`commit-style.ko.md`](github-workflow/commit-style.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |
| [`docs/github-workflow/pull-request-review-process.md`](github-workflow/pull-request-review-process.md) | [`pull-request-review-process.ko.md`](github-workflow/pull-request-review-process.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |
| [`docs/github-workflow/task-creation.md`](github-workflow/task-creation.md) | [`task-creation.ko.md`](github-workflow/task-creation.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |
| [`docs/github-workflow/task-template.md`](github-workflow/task-template.md) | [`task-template.ko.md`](github-workflow/task-template.ko.md) | Project and contribution guides (#103, Madina1727) | Translated |  |

### API and deployment

| File | Korean | Owner area | Status | Notes |
| --- | --- | --- | --- | --- |
| [`docs/deployment.md`](deployment.md) | [`deployment.ko.md`](deployment.ko.md) | API and deployment (#100, dkapro) | Translated |  |
| [`docs/api/README.md`](api/README.md) | [`README.ko.md`](api/README.ko.md) | API and deployment (#100, dkapro) | Translated |  |
| [`docs/api/architecture.md`](api/architecture.md) | [`architecture.ko.md`](api/architecture.ko.md) | API and deployment (#100, dkapro) | Translated |  |
| [`docs/api/configuration.md`](api/configuration.md) | [`configuration.ko.md`](api/configuration.ko.md) | API and deployment (#100, dkapro) | Translated |  |
| [`docs/api/deployment.md`](api/deployment.md) | [`deployment.ko.md`](api/deployment.ko.md) | API and deployment (#100, dkapro) | Translated |  |
| [`docs/api/endpoints.md`](api/endpoints.md) | [`endpoints.ko.md`](api/endpoints.ko.md) | API and deployment (#100, dkapro) | Translated |  |
| [`docs/api/model-management.md`](api/model-management.md) | [`model-management.ko.md`](api/model-management.ko.md) | API and deployment (#100, dkapro) | Translated |  |
| [`docs/api/operations.md`](api/operations.md) | [`operations.ko.md`](api/operations.ko.md) | API and deployment (#100, dkapro) | Translated |  |
| [`docs/api/security.md`](api/security.md) | [`security.ko.md`](api/security.ko.md) | API and deployment (#100, dkapro) | Translated |  |
| [`docs/api/testing.md`](api/testing.md) | [`testing.ko.md`](api/testing.ko.md) | API and deployment (#100, dkapro) | Translated |  |
| [`docs/huggingface/README.md`](huggingface/README.md) | - | API and deployment (#100, dkapro) | Not translated; owner to confirm | Hugging Face model card; starts with YAML metadata, so a language selector cannot be the first line |
| [`docs/legacy/render-api-deployment.md`](legacy/render-api-deployment.md) | - | API and deployment (#100, dkapro) | Not translated | Historical reference |

### Model, dataset and evaluation

| File | Korean | Owner area | Status | Notes |
| --- | --- | --- | --- | --- |
| [`docs/dataset/nih-chestxray14.md`](dataset/nih-chestxray14.md) | [`nih-chestxray14.ko.md`](dataset/nih-chestxray14.ko.md) | Model, dataset and evaluation (#101, bimoonity) | Translated |  |
| [`docs/dataset/preprocessing.md`](dataset/preprocessing.md) | [`preprocessing.ko.md`](dataset/preprocessing.ko.md) | Model, dataset and evaluation (#101, bimoonity) | Translated |  |
| [`docs/evaluation-pipeline.md`](evaluation-pipeline.md) | [`evaluation-pipeline.ko.md`](evaluation-pipeline.ko.md) | Model, dataset and evaluation (#101, bimoonity) | Translated |  |
| [`docs/model-evaluation-results.md`](model-evaluation-results.md) | [`model-evaluation-results.ko.md`](model-evaluation-results.ko.md) | Model, dataset and evaluation (#101, bimoonity) | Translated |  |
| [`docs/performance/README.md`](performance/README.md) | [`README.ko.md`](performance/README.ko.md) | Model, dataset and evaluation (#101, bimoonity) | Translated | Benchmark guide |
| [`docs/performance/2026-12-05_03-03-33_43cb2c5.md`](performance/2026-12-05_03-03-33_43cb2c5.md) | - | Model, dataset and evaluation (#101, bimoonity) | Not translated | Generated benchmark report |
| [`docs/results/resolution_clahe_results.md`](results/resolution_clahe_results.md) | - | Model, dataset and evaluation (#101, bimoonity) | Not translated | Generated experiment results |
| [`docs/results/gradcam_localization_results.md`](results/gradcam_localization_results.md) | - | Model, dataset and evaluation (#101, bimoonity) | Not translated | Generated Grad-CAM localisation results |

### Dashboard

| File | Korean | Owner area | Status | Notes |
| --- | --- | --- | --- | --- |
| [`docs/dashboard/README.md`](dashboard/README.md) | [`README.ko.md`](dashboard/README.ko.md) | Dashboard (#102, likamuradovna) | Translated |  |
| [`docs/dashboard/architecture.md`](dashboard/architecture.md) | [`architecture.ko.md`](dashboard/architecture.ko.md) | Dashboard (#102, likamuradovna) | Translated |  |
| [`docs/dashboard/configuration.md`](dashboard/configuration.md) | [`configuration.ko.md`](dashboard/configuration.ko.md) | Dashboard (#102, likamuradovna) | Translated |  |
| [`docs/dashboard/deployment.md`](dashboard/deployment.md) | [`deployment.ko.md`](dashboard/deployment.ko.md) | Dashboard (#102, likamuradovna) | Translated |  |
| [`docs/dashboard/design.md`](dashboard/design.md) | [`design.ko.md`](dashboard/design.ko.md) | Dashboard (#102, likamuradovna) | Translated |  |
| [`docs/dashboard/local-development.md`](dashboard/local-development.md) | [`local-development.ko.md`](dashboard/local-development.ko.md) | Dashboard (#102, likamuradovna) | Translated |  |
| [`docs/dashboard/testing-and-operations.md`](dashboard/testing-and-operations.md) | [`testing-and-operations.ko.md`](dashboard/testing-and-operations.ko.md) | Dashboard (#102, likamuradovna) | Translated |  |
| [`docs/dashboard/user-workflow.md`](dashboard/user-workflow.md) | [`user-workflow.ko.md`](dashboard/user-workflow.ko.md) | Dashboard (#102, likamuradovna) | Translated |  |

## Totals

51 English documents: 44 translated, 6 not translated on purpose, 1 owner to confirm.

When you add, translate or remove a document, update its row here in both the English and the Korean checklist.
