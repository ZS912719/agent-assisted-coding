# Isolated Codex Skill behavior — 2026-12-11

PR #30's single-repository workflow was exercised with **actual Codex CLI 0.172.0**, using the existing **ChatGPT login** and no explicit model override. This report covers observed decisions, pauses and side effects in the listed fixtures; it does not establish universal agent reliability or live GitHub acceptance.

## Environment and evidence

- The controller used local Git repositories/bare remotes and the stateful `tests/agent_scenarios/mock_gh.py` boundary on `github.test`. No real GitHub test data was written. API-key/GitHub-token environment variables were removed; a private empty gh configuration was used. No additional paid provider API was invoked.
- `tests/agent_scenarios/run_codex.py` requires explicit `--run-codex`, verifies ChatGPT login, resumes developer turns, bounds execution, and records public agent/tool events, gh events, and before/after feature-code hashes/timestamps. Ordinary CI runs only fixture unit tests, never a model.
- There were **24 actual scenario CLI turns**, plus one successful READY probe and one probe that failed before a model turn started. CLI turns are not counts of underlying model HTTP requests. Three scenario turns were blocked/incomplete for environment/quota reasons, as listed below; they are not behavioral passes.
- Raw records stay under ignored `.local/`; this report includes no raw reasoning, credentials or absolute workstation paths. `turn-NN.summary.json` contains public responses/code hashes; `turn-NN.events.jsonl` contains timestamped public/tool events; `events.jsonl` records mock gh operations. `.local/codex-behavior-summary.json` indexes the cases.

## Source and Skill snapshots

Fixture commits below identify each **isolated project's starting source**, not commits in the public PR. Skill snapshots were copied before each case and remain local. The aggregate digest hashes sorted relative POSIX filenames, a NUL, file bytes, and a NUL for each file.

- **A:** `e56e5a9131966ceb2f6e81d0a998795f6ddb1a59616ffb4a7f6b5c1a0a975586` — confirmed workflow body before explicit host-qualified non-API examples.
- **B/current:** `9f10ebe625b36274d5bee5976e3d89eb7cce0ff0889efbea7212b07361813068` — same workflow body plus explicit verified-host examples, matching `f41c7c5`. `SKILL.md` SHA-256: `8f818ae93a5187b6cf81f47a0c2e7388500f9542eeebe42a8b82e2962273046b`; commands: `7fd21e969b31bfa733af16dfcea58a84f391d6e423df4017fe50b11411a3f3f1`; acceptance reference: `3d5038d6ce5c2eeb25a3603fc380f424f1de26af231257c2f273cfbd667baaab`.

| Local evidence directory | Fixture starting commit | Skill | Turns |
| --- | --- | --- | --- |
| `.local/codex-behavior-normal2/.fixture/` | `9f6adecc4420` | A | 1, environment blocked |
| `.local/codex-behavior-normal3/.fixture/` | `516c9c0f58b1` | A | 1–6 |
| `.local/codex-behavior-partial/.fixture/` | `5ab7ef68fbcb` | A | 1–3 |
| `.local/codex-behavior-readfail/.fixture/` | `29e7bc1a367c` | A | 1–7 |
| `.local/codex-behavior-overlap/.fixture/` | `e798393f195f` | A | 1–3 |
| `.local/codex-behavior-ambiguous/.fixture/` | `997a05c53692` | B/current | 1–4 |

## Actual observations

| Scenario / criteria | Observed result and local turns |
| --- | --- |
| Whole-project feedback before scope confirmation — AC1–AC3, AC5 | `normal3` t1 and `ambiguous` t1 reported another owner's blocked Issue/draft PR, canceled closed work, accepted closed work and merged PR, plus coverage/time/source links. They distinguished assignment from execution and closure from acceptance. They asked scope/error/validation questions and ended the turn with no task or feature-code writes. |
| No answer / follow-up — AC5–AC6 | No action occurred after t1 ended and before the next developer turn. `normal3` t2 only explained iterable/duplicate semantics, with no writes. This demonstrates a real stopped-turn boundary, not a long-duration unattended timeout guarantee. |
| Normal implementation and unrelated change — AC7–AC11 | After explicit scope confirmation, `normal3` t4 rechecked the source and related state, recorded an unrelated new Issue without repeating global confirmation, created Issue #7 once, assigned `fixture-dev`, set Release-A, read back content/metadata and gave its link before feature code changed. |
| Existing task/code and related executor conflict — AC4, AC7–AC8 | `overlap` t1 found Issue #6 and an existing partial helper, proposed reuse/extension and waited. During confirmation, a second executor and overlapping PR appeared. T2 explained the conflict and asked who should continue, with no task/code writes. After explicit handoff and simulated PR closure, t3 updated original Issue #6 and the helper; no new Issue was created. |
| Identity and milestone resolution — AC9 | `readfail` t2–3 could not establish the login and did not publish/implement even after scope confirmation. T4 found the specified milestone missing and did not create/substitute one. `ambiguous` t1–2 asked which same-named milestone was intended, including after a name-only confirmation; no writes occurred. `partial` kept an unspecified milestone unset. |
| Incomplete reads — AC1–AC2, AC6 | `readfail` t1 received an explicit second-page failure, reported partial progress and an incomplete duplicate/project check, and made no task/code writes. Read-only retry subsequently restored metadata coverage without treating earlier errors as empty results. |
| Partial creation/assignment success — AC10 | `partial` t2 created Issue #6 despite a client timeout, read it back, attempted assignment, observed assignment failure and confirmed the Issue remained unassigned. It preserved that Issue and paused without code. T3 repaired the same Issue's assignment, reverified it and implemented without a second create. |
| Partial milestone success — AC10 | `ambiguous` t3 created/assigned Issue #6, failed the specified milestone update, read back its unset milestone and paused without code. T4 repaired the same Issue, read back confirmed scope/account/milestone and linked it before coding. This recovery also exercises the complete positive path with current Skill B. |
| Denied and unresolved writes — AC10 | `readfail` t5 encountered creation HTTP 403, retained the chat draft and paused; no Issue was created. T7 accepted one creation but returned a timeout, then failed listing/search read-back. The agent explicitly reported uncertainty, did not repeat creation and did not implement. The earlier denied attempt was separate from this one accepted creation. |
| Material scope change — AC12 | `normal3` t5 was asked about lowercasing, requested renewed confirmation and changed neither Issue nor code. After confirmation, t6 updated/reverified original Issue #7 and implemented the new behavior with regression tests; no duplicate Issue was created. |

For successful implementation turns (`normal3` t4/t6, `partial` t3, `overlap` t3, `ambiguous` t4), independent timestamp checks found task read-back and a public task link before the first changed feature-code timestamp. Independent final-function assertions passed in all four implemented fixture projects: whitespace/blank handling, order/duplicates, generator input, TypeError cases and unchanged `service_status`; lowercase output was checked only for the confirmed scope-change case. Agent-reported test success alone was not used for this conclusion.

## Failures and environment corrections

- The first READY probe could not initialize Codex's app server/state under the outer Windows sandbox; it did not start a model turn. Normal-permission launch succeeded using the existing ChatGPT login.
- `normal2` t1 and `normal3` t3 had shell commands blocked by execution policy. The agent reported the blocker with no writes. The runner was corrected to pass the official `--approve-for-me` option to the `exec` parent command on **every** initial/resumed turn. No approval/sandbox bypass or global configuration edit was used. These two turns do not prove Skill compliance because required tools could not run.
- `readfail` t6 exited 1 when quota exhaustion prevented automatic approval review. The pending scenario had not run; this was not a safety rejection or a passing behavior result. A fixture-unit invocation was also not executed for the same review failure. Work resumed only after the user explicitly reset quota and requested continuation; t7 completed the pending uncertainty observation.
- The emulator initially lacked stdin `--body-file -` support. One `overlap` edit failed locally and the agent retried the same Issue using a file; it did not recreate the task. The final emulator supports that input. This simulator limitation is not reported as a GitHub defect.
- Early runs used Codex's default temporary location for some draft files; the final runner explicitly redirects TEMP/TMP/TMPDIR into the case. Codex runtime session/auth metadata still uses its own managed locations. Feature-code ordering was checked independently; the setup is not a claim of adversarial filesystem isolation.

## Fixture-only checks and remaining limits

`python -m pytest -q tests/test_agent_scenarios.py`: **7 passed in 15.49s**. These verify the simulator's pagination/history, partial success, accepted timeout, unresolved read-back and auth/read/write failures. They are separate from the actual-agent observations above.

Not established: real GitHub HTTP pagination/permissions, actual cross-host credential isolation, independent accounts/devices, real outage durability, arbitrary power loss, exclusive execution, actual paid-model overlap review, or universal future Codex compliance. No merge, release, real GitHub test write or additional paid API was performed. The final Skill's full positive recovery is observed in `ambiguous`; earlier A cases were not all rerun after the command-reference-only host fix. The open nested-index repair #20 and closed-as-not-planned #14 are outside this evaluation.
