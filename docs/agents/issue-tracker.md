# Issue tracker: GitHub

Issues and specs for this repository live in GitHub Issues. Use the `gh` CLI for issue operations.

## Conventions

- Create an issue with `gh issue create --title "..." --body "..."`.
- Read an issue with `gh issue view <number> --json number,title,body,labels,comments`.
- List issues with `gh issue list --state open`.
- Add or remove labels with `gh issue edit <number> --add-label "..."` or `--remove-label "..."`.
- Comment with `gh issue comment <number> --body "..."`.
- Close an issue with `gh issue close <number>` after posting the resolution.
- Use GitHub's native issue dependencies where available. If unavailable, record blockers in the issue body.

Infer the repository from the configured Git remote. File issues only in `MattyS2609/WHACK`.

## Pull requests as a triage surface

PRs as a request surface: no.
