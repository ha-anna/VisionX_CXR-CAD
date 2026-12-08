[English](task-creation.md) | [한국어](task-creation.ko.md)

# GitHub Projects에서 작업 만들기

**VisionX CXR-CAD 팀 안내서**

새 Issue를 작성할 때는 [작업 템플릿](task-template.ko.md)을 사용합니다.

1. **이미 있는 작업인지 확인합니다.** 중복을 만들지 않도록 Project와 저장소의 Issue를 먼저 검색합니다.
2. **GitHub Issue를 만듭니다.** VisionX CXR-CAD 저장소에서 **Issues → New issue**를 선택합니다. 사용할 수 있는 템플릿이 있으면 사용합니다. 각 작업은 하나의 분명한 결과에 집중합니다.
3. **명확한 제목과 설명을 씁니다.** 제목은 `[CATEGORY] Action + specific outcome` 형식으로 씁니다(예: `[INFRA] Verify GitHub workflow`). 팀에서 이미 쓰는 카테고리 접두어를 사용합니다. 해야 할 일과 짧은 완료 체크리스트를 포함합니다. Issue를 만든 후에는 설명에 정확한 브랜치 이름을 추가합니다: `<issue-number>-<short-task-description>`(소문자, 하이픈 사용, 카테고리 접두어 제외). Issue #6이라면 `6-verify-github-workflow`입니다.
4. **Project에 추가합니다.** Issue의 **Projects**에서 팀 Project를 선택합니다. 필요하면 Project에서 **Add item**을 사용하고 Issue URL을 붙여 넣습니다.
5. **세부 정보를 설정합니다.** 담당자가 정해졌으면 지정하고, 정해지지 않았으면 비워 둡니다. 관련된 기존 레이블을 추가하고, 팀에서 사용한다면 우선순위 등 Project 필드도 채웁니다.
6. **상태를 설정합니다.** Project의 초기 상태(예: **Todo** 또는 **Backlog**)를 사용합니다. 작업을 시작할 때만 **In Progress**로 옮깁니다.

Project에서 초안 항목(draft item)을 만들었다면, 개발을 시작하기 전에 항목 메뉴에서 VisionX CXR-CAD 저장소의 **Issue로 변환(convert to issue)** 합니다.

## 간단한 예시

**제목:** [INFRA] Verify GitHub workflow

**Issue:** #6

**브랜치:** `6-verify-github-workflow`

**설명:** 팀이 Issue → 브랜치 → PR → 리뷰 → 병합 워크플로를 끝까지 진행할 수 있는지 확인합니다.

**완료 조건:**

- [ ] 테스트 PR이 `Closes #6`으로 Issue와 연결된다.
- [ ] 일반 **Merge pull request** 전에 팀원이 PR을 승인한다.
- [ ] Issue가 닫히고 Project 항목이 **Done**이 된다.

## 요약

**중복 확인 → Issue 생성 → 정확한 브랜치 이름 추가 → Project에 추가 → 담당자와 필드 설정 → 초기 상태 → 시작하면 In Progress**

다음: [브랜치와 풀 리퀘스트](branches-and-pull-requests.ko.md)

GitHub 도움말: [Issue 만들기](https://docs.github.com/ko/issues/tracking-your-work-with-issues/using-issues/creating-an-issue) · [Project 항목 추가](https://docs.github.com/ko/issues/planning-and-tracking-with-projects/managing-items-in-your-project/adding-items-to-your-project)
