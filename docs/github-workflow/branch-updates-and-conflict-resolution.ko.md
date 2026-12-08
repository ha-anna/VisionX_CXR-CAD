[English](branch-updates-and-conflict-resolution.md) | [한국어](branch-updates-and-conflict-resolution.ko.md)

# 브랜치 업데이트와 충돌 처리

**VisionX CXR-CAD 팀 안내서**

작업 브랜치에 `main`의 최신 변경 사항이 필요하거나 GitHub가 충돌을 알리면 브랜치를 업데이트합니다. 먼저 현재 작업을 커밋하고, `git status`로 커밋하지 않은 변경 사항이 없는지 확인하십시오.

## 브랜치 업데이트

Issue #6의 예시입니다.

```bash
git switch 6-verify-github-workflow
git fetch origin
git merge origin/main
```

병합에 성공하면 관련 검사를 실행하고 푸시합니다.

```bash
git push origin 6-verify-github-workflow
```

`main`을 브랜치로 가져올 때는 **merge**를 사용합니다. 이 팀 워크플로에서는 rebase나 force-push를 하지 않습니다.

## 충돌이 발생한 경우

1. `git status`를 실행하여 충돌이 난 파일을 확인합니다.
2. 각 파일을 열고, 다음과 같이 표시된 부분을 해결합니다.

```text
<<<<<<< HEAD
Your task branch's version
=======
The version from main
>>>>>>> origin/main
```

`HEAD` 쪽은 작업 브랜치의 내용이고, `origin/main` 쪽은 `main`의 내용입니다.

3. 필요에 따라 양쪽 변경 사항을 유지하거나 합쳐서 올바른 최종 결과로 고칩니다. 표시 줄은 삭제합니다. 한쪽을 무조건 받아들이지 말고, 의도한 결과가 분명하지 않으면 다른 작성자에게 물어보십시오.
4. 파일을 저장한 다음, 해결한 파일을 하나씩 스테이징하고 병합을 마칩니다.

```bash
git add path/to/resolved-file
git merge --continue
```

5. 최종 변경 사항을 확인하고, 관련 검사를 실행한 뒤 브랜치를 푸시합니다. 열려 있는 PR이 있으면 자동으로 업데이트되므로, 리뷰어에게 변경 사항을 다시 확인해 달라고 요청합니다.

끝나지 않은 병합을 취소하고 나중에 다시 시도하려면 다음을 실행합니다.

```bash
git merge --abort
```

## 요약

**현재 작업 커밋 → Fetch → `origin/main` 병합 → 충돌 해결 → 스테이징 후 병합 완료 → 검사 → 푸시 → 다시 리뷰 요청**
