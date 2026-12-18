# gh/Git phase commands

Set REPOSITORY (owner/name), GITHUB_HOST, BASE_BRANCH, fixed SOURCE_COMMIT/KNOWLEDGE_COMMIT and CONTEXT_PATH in your shell. PowerShell example: `$REPOSITORY = 'OWNER/REPO'`; POSIX: `REPOSITORY='OWNER/REPO'`. Verify origin first. These are phase examples, not an unattended script or permission to write. Check each exit status before dependent actions.

## Remote reads and task-specific history

```sh
gh auth status --hostname "$GITHUB_HOST"
gh api --hostname "$GITHUB_HOST" user --jq .login
gh repo view "${GITHUB_HOST}/${REPOSITORY}" --json nameWithOwner,url
git status --short
git remote -v
git fetch origin --prune
git rev-parse HEAD
git rev-parse "origin/$BASE_BRANCH"
git log --oneline "HEAD...origin/$BASE_BRANCH"
git log --oneline "origin/$BASE_BRANCH" -- "$AFFECTED_PATH"
gh api --hostname "$GITHUB_HOST" --method GET --paginate search/issues -f "q=repo:$REPOSITORY in:title,body,comments $TERM" -F per_page=100
git show "${SOURCE_COMMIT}:AGENTS.md"
git show "${KNOWLEDGE_COMMIT}:${CONTEXT_PATH}"
```

Set AFFECTED_PATH to a changed file or directory. Run the search separately for each behavior term and affected path (TERM), including useful basenames or symbols. Leave state and type unrestricted. Deduplicate by number. Check each page's items, incomplete_results and total_count. Split capped searches by date or type and finish every partition. On failed or unresolved incomplete reads, report the gap and pause dependent work.

Path text may be absent from discussions. Follow references from Git history and linked Issues/PRs even when absent from search. `search/issues` returns both Issues and PRs (distinguished by the `pull_request` field); inspect relevant PR diffs, merge status and review discussions. Read requirements, blockers and handoffs:

```sh
gh api --hostname "$GITHUB_HOST" --paginate "repos/$REPOSITORY/issues/$ISSUE_NUMBER/comments?per_page=100"
gh pr view "$PR_NUMBER" --repo "${GITHUB_HOST}/${REPOSITORY}" --json number,title,state,isDraft,mergedAt,baseRefOid,headRefOid,url
```

Report terms, paths, gaps and matching pages only. Never claim repository-wide coverage. Report time/coverage/related open work/owners/milestones/evidenced blockers/unknowns/closed and merged summary with links. Then give a risk-scaled walkthrough of the affected implementation and material impact/compatibility/rollback risks, carry forward confirmed decisions, ask only about unresolved boundaries (or request consolidated confirmation when an explicit gate still applies), and **wait for the developer**.

## Handoff reads

Set HANDOFF_SINCE to the UTC timestamp at the start of the disclosed recent window. Read open Issues and PRs regardless of age, then read updates since that cutoff:

```sh
gh api --hostname "$GITHUB_HOST" --paginate "repos/$REPOSITORY/issues?state=open&per_page=100"
gh api --hostname "$GITHUB_HOST" --paginate "repos/$REPOSITORY/pulls?state=open&per_page=100"
gh api --hostname "$GITHUB_HOST" --paginate "repos/$REPOSITORY/issues?state=all&since=$HANDOFF_SINCE&per_page=100"
```

The Issues endpoint can include PRs. Use the `pull_request` field to distinguish them, deduplicate by number, and use the PR detail command above to verify recent PR outcomes when needed. Read discussions supporting active work, recent changes and blockers. Report the cutoff, coverage and gaps. If a necessary page fails, report verified results as partial and pause dependent handoff steps.

## Explicit full repository review

```sh
gh api --hostname "$GITHUB_HOST" --paginate "repos/$REPOSITORY/issues?state=all&per_page=100"
gh api --hostname "$GITHUB_HOST" --paginate "repos/$REPOSITORY/pulls?state=all&per_page=100"
```

Keep Issue rows from the Issues endpoint and use the Pulls endpoint for PR metadata. Follow pagination to exhaustion on both endpoints. Check each command's exit status even if it already emitted records. Report read time, collections covered and any gaps. Any failed or incomplete page makes full coverage unverified. Report the partial findings and pause work that requires a complete review.

## Only after explicit scope confirmation

Repeat relevant searches and recheck related Issues/PRs/comments and remote source. Clarify relevant conflicts; record unrelated changes without repeating whole confirmation. Establish current gh login on the verified host again before writing. Milestone is optional: exact existing name/number specified by developer, no automatic choice. Reuse/update a confirmed matching task rather than duplicate it.

Prepare UTF-8 ISSUE_BODY_FILE with confirmed goal, scope/exclusions, exceptions, acceptance, validation and links. If a new task is needed:

```sh
gh issue create --repo "${GITHUB_HOST}/${REPOSITORY}" --title "$ISSUE_TITLE" --body-file "$ISSUE_BODY_FILE"
```

Capture its number/link. If creation times out, search/read remote Issues and compare intended body, author and creation context before retry. Ambiguous results require reconciliation. Do not create another Issue for missing metadata.

Set GH_LOGIN from the host identity read; ISSUE_NUMBER is the established task. Assign, then verify and apply MILESTONE **only if specified and resolved** (missing or ambiguous milestone stops writes):

```sh
gh issue edit "$ISSUE_NUMBER" --repo "${GITHUB_HOST}/${REPOSITORY}" --add-assignee "$GH_LOGIN"
```

```sh
# Only if the developer specified a milestone: verify exact existing match before editing
gh api --hostname "$GITHUB_HOST" --paginate "repos/$REPOSITORY/milestones?state=all&per_page=100"
gh issue edit "$ISSUE_NUMBER" --repo "${GITHUB_HOST}/${REPOSITORY}" --milestone "$MILESTONE"
```

Read back actual content/metadata, not just exit status:

```sh
gh issue view "$ISSUE_NUMBER" --repo "${GITHUB_HOST}/${REPOSITORY}" --json number,title,body,state,assignees,milestone,url
```

If intended fields are missing/wrong, retain the same Issue, report partial success and pause implementation. If verified, give the developer its link and implement without another approval ritual.

## Delivery

Reread relevant task/comments and compare PR head/confirmed requirements. Use UTF-8 body files, not shell interpolation of untrusted content. After branch publication is authorized:

```sh
gh issue comment "$ISSUE_NUMBER" --repo "${GITHUB_HOST}/${REPOSITORY}" --body-file "$COMMENT_FILE"
gh pr create --repo "${GITHUB_HOST}/${REPOSITORY}" --base "$BASE_BRANCH" --head "$BRANCH_NAME" --draft --title "$PR_TITLE" --body-file "$PR_BODY_FILE"
```

Evidence includes status/executor, confirmed requirements, source/knowledge commits, delivery link, before/after behavior (or intended invariant for behavior-preserving changes), linked observations versus labeled expected outcomes, validation/limits, residual risks, assumptions and unfinished work/next executor (including where any incomplete check stopped). On uncertainty, inspect effects first and stop dependent writes. Never blindly replay comments, PRs or uncertain agent execution.
