[English](README.md) | [한국어](README.ko.md)

# GitHub 워크플로

VisionX CXR-CAD 협업자를 위한 짧은 안내서입니다. 작업 생성부터 시작한 다음, 브랜치와 PR 워크플로를 따르십시오.

| 안내서 | 읽어야 할 때 |
| --- | --- |
| [작업 생성](task-creation.ko.md) | GitHub Projects에 새 작업을 만들기 전 |
| [작업 템플릿](task-template.ko.md) | GitHub Issue를 작성할 때 |
| [브랜치와 풀 리퀘스트](branches-and-pull-requests.ko.md) | Issue 작업을 시작하기 전 |
| [커밋 스타일](commit-style.ko.md) | 커밋 메시지를 작성할 때 |
| [풀 리퀘스트 리뷰 절차](pull-request-review-process.ko.md) | 팀원의 PR을 리뷰할 때 |
| [브랜치 업데이트와 충돌 해결](branch-updates-and-conflict-resolution.ko.md) | `main`의 변경 사항을 내 브랜치로 가져오거나 충돌을 해결할 때 |

**팀 워크플로:** Issue → In Progress → 브랜치 → 커밋/푸시 → PR → In Review → 팀원 1명 승인 → Merge pull request → Done

## 영어 문서와 한국어 문서의 동기화

영어 파일이 기준 문서입니다. 한국어 번역은 같은 폴더에 `.ko.md` 접미사를 붙여 둡니다. 예를 들어 `commit-style.md`의 번역은 `commit-style.ko.md`입니다.

- 한국어 버전이 있는 영어 문서를 수정하면 같은 PR에서 한국어 파일도 함께 수정합니다. 직접 번역할 수 없다면 PR 설명에 그 사실을 적고, 번역을 위한 Issue를 만듭니다.
- 새 문서를 추가하고 번역이 준비되면 두 파일의 맨 위에 언어 선택 줄 `[English](<name>.md) | [한국어](<name>.ko.md)`를 넣습니다.
- 한국어 문서에서 다른 안내서를 링크할 때는 한국어 버전이 있으면 한국어 버전을, 없으면 영어 파일을 링크합니다.
- [번역 스타일 가이드](../translation-style-guide.md)(영문)의 용어를 사용합니다. 코드, 명령어, 경로, 수치는 영어 파일과 똑같이 유지합니다.
- 새 문서와 번역 상태는 [문서 현황](../documentation-status.ko.md) 체크리스트에 기록합니다.

리뷰어는 두 언어 버전의 내용이 같은지, 언어 링크가 제대로 동작하는지 확인합니다.
