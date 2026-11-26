# Implementation prompts

## Add an npm installation entry point

> Add npm packaging and installation/startup scripts for the existing Python CLI and stdio MCP server, and explain the advantages and limits of npm compared with Python installation. Preserve Python 3.12+ as the backend runtime and the original Python entry point. Bundle the dependency-free SQLite application source in a private npm archive, provide an ak executable, detect a compatible Python runtime with an explicit AK_PYTHON override, and offer an explicit Python/Git check without automatic downloads or pip installs. Preserve caller-relative data paths, literal arguments, stdio protocol output, process exit status, OS identity, and operator/agent boundaries. Include focused launcher and real subprocess tests, verify the packed archive can be installed and run outside the checkout, exclude local state and secrets from the package, document reproducible team installation and MCP launch commands, update the project vault and ignored Chinese progress record, and commit the change using Conventional Commits. Do not publish to the npm registry or deploy a remote service.

## Apply Ponytail to this repository

> Apply the workspace instructions from DietrichGebert/ponytail to this repository. Use the upstream compact rules as a basis for a root `AGENTS.md` that applies automatically to agents that read it. Keep the integration at repository scope and preserve project conventions for code, commits, the README, progress tracking, and the knowledge vault. Record this prompt with the change, verify that the progress file is ignored, and commit the repository instructions using Conventional Commits.
