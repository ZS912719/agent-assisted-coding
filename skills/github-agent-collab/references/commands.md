# gh / Git command examples

Run from the target source checkout. Set the following values in your shell; replace examples with the repository, Issue and confirmed revisions for the task. These are command examples, not a script that grants authorization. Run each stage only when relevant and inspect its output before proceeding.

PowerShell:

```powershell
$REPOSITORY = 'OWNER/REPO'
$ISSUE_NUMBER = '123'
$BASE_BRANCH = 'main'
$SOURCE_COMMIT = 'FULL_SOURCE_COMMIT_SHA'
$KNOWLEDGE_COMMIT = 'FULL_KNOWLEDGE_COMMIT_SHA'
$CONTEXT_PATH = 'docs/decisions/example.md'
$COMMENT_FILE = 'completion.md'
$PR_BODY_FILE = 'pr-description.md'
$BRANCH_NAME = 'codex/task-name'
```

POSIX shell: use the same assignments without `$` before the variable name (for example `REPOSITORY='OWNER/REPO'`). Quote the variables as below in either shell. A task may use the source commit for knowledge too. A separate knowledge branch is optional; fetch its selected commit explicitly if it is not locally available. `origin` below must be verified as the intended remote; substitute the actual name when different.

## Read preflight

`gh auth status` checks the current login without printing a token. If authentication is missing, have the user configure it privately; never use `gh auth token` in a transcript.

```sh
gh auth status
git status --short
git remote -v
git fetch origin --prune
git rev-parse HEAD
git rev-parse "origin/$BASE_BRANCH"
git log --oneline "HEAD...origin/$BASE_BRANCH"
gh issue view "$ISSUE_NUMBER" --repo "$REPOSITORY" --json number,title,body,state,assignees,labels,url,updatedAt
gh api --paginate "repos/$REPOSITORY/issues/$ISSUE_NUMBER/comments?per_page=100" --jq '.[] | {id, user: .user.login, body, updated_at, html_url}'
gh api --paginate "repos/$REPOSITORY/issues?state=open&per_page=100" --jq '.[] | {number, title, body, html_url, pull_request}'
git show "${SOURCE_COMMIT}:AGENTS.md"
git show "${KNOWLEDGE_COMMIT}:${CONTEXT_PATH}"
```

Braces delimit variables before `:` in both PowerShell and POSIX shells.

The REST Issues list includes open PRs; it supplies related-work discovery, not a verdict. Read relevant items and inspect code, and search closed Issues/PRs with task-specific terms when needed. Inspect **every** comments page; a later comment can supersede an earlier requirement. Nonzero exit status blocks dependent work. Do not pipe failures into a parser that makes them look like empty JSON.

## Before publishing

Repeat the Issue and comments reads above. Inspect the specific linked PR as needed:

```sh
gh pr view "$BRANCH_NAME" --repo "$REPOSITORY" --json number,title,body,state,isDraft,baseRefOid,headRefOid,url
```

A missing PR is expected before first creation; distinguish that from an auth/network error. Compare the observed requirements/head with the ones actually implemented. Keep local evidence files private or tracked according to the target repository's policy. Use UTF-8 files and `--body-file` for multiline text, not shell interpolation of Issue content.

Completion comment template (edit before writing):

```markdown
Status: in_review
Executor: <worker / device>
Requirements: <Issue and confirmed comment links>
Source commit: <full SHA>
Knowledge: <commit and selected document paths>
Delivery: <PR URL or branch/commit pending PR>
Validation: <commands, results, what they prove>
Not checked: <skips and material gaps>
Assumptions / tradeoffs: <relevant decisions>
Remaining work / handoff: <next executor and next action, or none>
```

Only after publication is authorized and those files contain the actual evidence:

```sh
gh issue comment "$ISSUE_NUMBER" --repo "$REPOSITORY" --body-file "$COMMENT_FILE"
gh pr create --repo "$REPOSITORY" --base "$BASE_BRANCH" --head "$BRANCH_NAME" --draft --title "Describe the delivered change" --body-file "$PR_BODY_FILE"
```

Push the authorized branch before PR creation. On a timeout, first re-read all Issue comments or list/view PRs for that head and compare the intended content. Do not blindly repeat either command. Ordinary comments append; they do not have `ak-github`'s own-author summary idempotency or `ak-sync`'s persisted reconciliation. If remote state remains ambiguous, report it and stop dependent writes.
