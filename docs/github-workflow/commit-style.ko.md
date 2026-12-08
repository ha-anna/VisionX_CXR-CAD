[English](commit-style.md) | [한국어](commit-style.ko.md)

# 커밋 스타일

**VisionX CXR-CAD 팀 규칙**

## 메시지 형식

```text
type: short description
```

type은 소문자로 쓰고, 설명은 `add`, `fix`, `update`, `remove` 같은 동사로 시작합니다. 첫 줄은 짧게 쓰고(72자 이하 권장), 끝에 마침표를 붙이지 않습니다.

| type | 용도 |
| --- | --- |
| `feat` | 새 기능 |
| `fix` | 버그 수정 |
| `docs` | 문서 변경 |
| `test` | 테스트 추가 또는 수정 |
| `refactor` | 동작을 바꾸지 않는 코드 구조 변경 |
| `chore` | 저장소 설정, 의존성, 유지 보수 |

## 예시

```text
feat: add patient-wise data split
fix: correct image normalization
docs: add GitHub workflow guides
test: check for patient overlap between splits
refactor: extract preprocessing into a shared function
chore: configure pull request checks
```

Issue 제목에는 `[INFRA]` 같은 접두어를 쓸 수 있지만, 커밋 메시지에는 위의 type을 사용합니다. Issue 번호는 브랜치 이름에 넣고, PR 설명에는 `Closes #N`을 포함합니다.

## 커밋할 내용

- 각 커밋에는 하나의 논리적 변경만 담습니다.
- 커밋하기 전에 변경된 파일을 검토하고, 관련 없는 변경, 데이터셋, 환자 정보, 인증 정보, 큰 모델 파일은 제외합니다.
- `updates`, `stuff`, `final version`처럼 모호한 메시지는 피합니다.
- 변경 이유가 분명하지 않으면 제목 뒤에 빈 줄을 하나 넣고 왜 필요한지 간단히 설명합니다.

## 요약

**변경 사항 검토 → 하나의 논리적 변경으로 묶기 → `type: 동작 + 설명` 작성 → 커밋 → 작업 브랜치에 푸시**
