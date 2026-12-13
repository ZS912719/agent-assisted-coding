# Repository instructions

## Ponytail

These project-wide rules adapt [Ponytail's compact instructions](https://github.com/DietrichGebert/ponytail/blob/main/AGENTS.md).

- Before editing, trace the affected behavior through its callers, configuration, tests, and fixtures. Check compatibility and data risks before choosing the scope.
- Make the smallest complete change. Prefer existing repository code and conventions, then the standard library or platform, then installed dependencies. Keep the implementation readable and add abstractions or dependencies only when the task needs them.
- For a bug fix, inspect all callers and fix the root cause in the shared implementation. Preserve validation and error handling when moving or consolidating code.
- Add a focused regression test or self-check for new nontrivial behavior. Preserve trust-boundary validation, data-loss protections, security, accessibility, and requested behavior.
- Report checks performed, material gaps, and known limitations when handing off the change.

## Project conventions

- Start code-writing tasks only after an explicit user implementation request. Before implementation, inspect and compare remote branch changes, then check GitHub Issues and open PRs for existing work. When no matching task exists, create single-responsibility Issues with goal, scope, acceptance and validation fields, and ask the user to allocate them.
- For GitHub-first collaboration, follow [the task/context workflow](docs/github-first.md). GitHub assignees are accountable people; explicit worker/device assignment does not provide a distributed lease. Keep model reviews advisory and record incomplete checks honestly.
- Reuse a shared branch for Issues in the same milestone. Create the milestone branch when it does not exist.

- Write code identifiers and comments in English. Use English [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) messages and split large changes into focused commits.
- Limit the README to dependencies, code structure, deployment, and usage unless requested otherwise. Use relative paths.
- Record each implementation request and the chosen approach as a reproducible English prompt in [Implementation Prompts](docs/implementation-prompts.md). Commit it with the change.
- After each completed or reverted implementation task, update the ignored `LOCAL_PROGRESS.md` in Chinese with progress and structural changes.
- When relevant, inspect the project's knowledge vault with `git show` before implementation. Update the corresponding knowledge after the task and keep the context index current.
