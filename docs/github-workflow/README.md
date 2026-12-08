[English](README.md) | [한국어](README.ko.md)

# GitHub Workflow

Short guides for VisionX CXR-CAD collaborators. Start with task creation, then follow the branch and PR workflow.

| Guide | When to read it |
| --- | --- |
| [Creating Tasks](task-creation.md) | Before creating a new task in GitHub Projects. |
| [Task Template](task-template.md) | When writing a GitHub Issue. |
| [Branches and Pull Requests](branches-and-pull-requests.md) | Before starting work on an Issue. |
| [Commit Style](commit-style.md) | When writing commit messages. |
| [Pull Request Review Process](pull-request-review-process.md) | When reviewing a teammate's PR. |
| [Branch Updates and Conflict Resolution](branch-updates-and-conflict-resolution.md) | When bringing changes from `main` into your branch or resolving conflicts. |

**Team workflow:** Issue → In Progress → Branch → Commit/push → PR → In Review → 1 teammate approval → Merge pull request → Done.

## Keeping English and Korean Documentation in Sync

The English file is the source of truth. Its Korean translation sits in the same folder with the `.ko.md` suffix, for example `commit-style.md` and `commit-style.ko.md`.

- When you change an English document that has a Korean version, update the Korean file in the same PR. If you cannot translate the change yourself, say so in the PR description and open an Issue for the translation.
- When you add a new document, add the language selector `[English](<name>.md) | [한국어](<name>.ko.md)` at the top of both files once the translation exists.
- In Korean documents, link to the Korean version of another guide when one exists; otherwise link to the English file.
- Use the terms in the [translation style guide](../translation-style-guide.md). Keep code, commands, paths and numbers exactly as in the English file.
- Record new documents and their translation status in the [documentation status](../documentation-status.md) checklist.

Reviewers check that both language versions say the same thing and that the language links work.
