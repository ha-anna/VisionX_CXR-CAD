[English](branches-and-pull-requests.md) | [한국어](branches-and-pull-requests.ko.md)

# 브랜치와 풀 리퀘스트

**VisionX CXR-CAD 팀 워크플로**

1. **Issue를 고릅니다.** 자신을 담당자로 지정하고 Project 항목을 **In Progress**로 옮깁니다.
2. **Issue에서 브랜치를 만듭니다.** Issue의 **Development** 섹션에서 **Create a branch**를 선택하고, `main`을 기준으로 Issue 번호가 들어간 브랜치를 만듭니다: `12-patient-wise-split`. 수정하기 전에 로컬에서 이 브랜치를 fetch하고 전환합니다.
3. **작업하고 커밋하고 푸시합니다.** 변경 사항은 Issue에 집중합니다. 명확한 커밋 메시지를 쓰고 브랜치를 GitHub에 푸시합니다.
4. **`main`으로 PR을 엽니다.** 변경 내용과 확인 방법을 간단히 설명합니다. `Closes #12`를 포함합니다(`12`는 자신의 Issue 번호로 바꿉니다). Project 항목을 **In Review**로 옮기고 팀원에게 리뷰를 요청합니다.
5. **리뷰 코멘트를 반영합니다.** 필요한 수정을 하고 같은 브랜치에 커밋하고 푸시합니다. 병합하기 전에 **팀원 1명의 승인**을 받아야 하며, 수정 후 필요하면 다시 리뷰를 요청합니다.
6. **병합하고 정리합니다.** 일반 **Merge pull request**를 선택하고 확인합니다. squash나 rebase는 **사용하지 않습니다**. Issue가 닫혔는지 확인하고, Project 항목을 **Done**으로 옮기고, 병합된 브랜치를 GitHub에서 삭제합니다.
7. **로컬 `main`을 업데이트합니다.** 다음 작업을 시작하기 전에 `main`으로 전환하고 최신 변경 사항을 pull합니다.

## 간단한 예시

Issue **#12: Implement patient-wise data split** → 브랜치 `12-patient-wise-split` → `Closes #12`를 포함한 `main` 대상 PR → 팀원 승인 → **Merge pull request**

병합한 후에는 다음을 실행합니다.

```bash
git switch main
git pull origin main
git branch -d 12-patient-wise-split
```

## 요약

**Issue 담당 → In Progress → 브랜치 → 커밋/푸시 → PR + `Closes #N` → In Review → 코멘트 반영 + 승인 1건 → Merge pull request → Issue 닫힘 + Done → 브랜치 삭제 → `main` pull**
