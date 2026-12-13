# Security Policy

This repository distributes a Claude Code plugin. Its components can influence agent behavior, run local commands, read and write files, and start external tools. Review plugin updates and executable components before you enable them in a sensitive environment.

## Supported versions

Security fixes go to the latest published release and the `main` branch. Older releases may not get backports. If you find an issue in an older release, report it with the affected version so maintainers can assess its impact.

| Version | Receives security fixes |
| --- | --- |
| `main` | Yes |
| Latest published release | Yes |
| Older releases | Not guaranteed |

## Reporting a vulnerability

> [!IMPORTANT]
> Report vulnerabilities privately. Do not put exploit details, credentials or sensitive files in a public issue or pull request.

1. Open the repository's **Security** tab and select **Report a vulnerability**, if private vulnerability reporting is enabled.
2. Describe the affected release or commit, the plugin component, any prerequisites, the steps to reproduce and the potential impact. Add a minimal proof of concept when it helps, with all secrets removed.
3. If private reporting is unavailable, open a public issue that asks for a private security contact channel and nothing else. Leave the vulnerability details out of it.

Maintainers will assess reports, coordinate a fix, and decide whether a GitHub Security Advisory or release notice is appropriate. Timing depends on severity, reproducibility and maintainer availability. No fixed service-level agreement is implied.

## What to report

Reports are most useful when they involve one of these areas.

| Area | Examples |
| --- | --- |
| Hooks and executables | Unsafe subprocess execution, command injection, unexpected side effects, access outside intended paths |
| Skills, agents and workflows | Instructions that lead to unsafe tool use, disclose sensitive data, edit files outside what the user approved, or bypass expected user approval |
| Reports | A secret copied from code into a report that leaves the machine, a report written outside `.radaway/`, a gate command run without the user's approval |
| Plugin manifests and configuration | Unsafe defaults, path traversal, unintended component loading, insecure handling of environment variables |
| Settings and rules | A repository's `.claude/radaway/` files making radaway run code, a rule folder outside the three documented scopes being loaded, a repository's own ast-grep configuration or custom language library being used |
| Dependencies and releases | Compromised packages, vulnerable transitive dependencies, tampered artifacts, weaknesses in CI and release automation |

## Automated security checks

The repository uses PySentry to audit Python dependency metadata and resolved dependencies. Scanner policy, including failure thresholds and advisory sources, lives in `pyproject.toml`. uv installs the scanner through the `security` dependency group.

| Check | Workflow | Behavior |
| --- | --- | --- |
| Dependency audit in CI | `.github/actions/pysentry`, run by the quality job in `.github/workflows/ci.yml` before any dependency is installed | A composite action that checks dependencies. A successful result can be reused from a cache keyed to dependency metadata and an ISO-week window. |
| Scheduled audit | `.github/workflows/weekly-security-scan.yml` | Runs weekly and forces a fresh scan whether or not dependencies changed. It can also be started manually. |

What happens with the results:

- SARIF reports go to GitHub Code Scanning where repository permissions and features allow it.
- Scheduled runs also keep a report artifact when one is produced.
- A failing scheduled audit creates or updates a GitHub issue with an audit summary and any available findings. A later successful audit closes the open tracking issue.

> [!NOTE]
> An audit can fail for reasons other than a known vulnerability, such as a scanner or infrastructure error. A missing SARIF report does not mean the repository passed its security checks.

### Limitations

These checks find issues covered by their advisory sources and configured policies. They do not show that the plugin, its dependencies or its releases are free of malicious behavior. Dependency auditing in particular does not reliably detect prompt injection, unsafe agent instructions, malicious hooks, compromised MCP servers, secret exfiltration or undisclosed vulnerabilities.

> [!WARNING]
> Automated tracking issues are public, so they are not a disclosure channel. If a finding involves an unreported exploitable weakness or sensitive data, report it privately and keep the extra details out of the issue.

## What the plugin runs

- **The roster hook.** `hooks/hooks.json` runs `hooks/dispatch-hook.sh` before every Agent tool call, which runs `hooks/roster.py` through `uv run` within a time limit. The roster reads the call and prints a decision. It refuses a dispatch only when a radaway agent dispatches an agent outside its roster: `wasteland-physician` may dispatch only `geiger-counter`, and `geiger-counter`, `liquidator` and `ham-radio` dispatch nobody, inside or outside the plugin. A dispatch whose caller is not a radaway agent is left alone. When the roster cannot run or runs out of time, a radaway agent's dispatch is refused and any other goes ahead with a notice. When the roster runs but cannot read its input, the dispatch goes ahead. It is not a permission control: it does not run or approve commands, and it does not replace the permission prompts of Claude Code.
- **The launchers.** `bin/radaway-*` start the plugin's Python packages with `uv run --no-project`. The first run on a machine downloads the dependencies the packages pin, from PyPI, into uv's cache. Nothing is installed into the repository under review. The instruments read source files, read git history through libgit2 and run `ast-grep`; they do not execute the code they read.
- **The gate.** `radaway-report decide ... --status fixed --gate COMMAND` runs COMMAND in the repository root, split by shell rules but not through a shell, and refuses to record the fix when it fails. The skills pass the test command the user agreed to. Treat a gate like any command you approve: it runs with your privileges.
- **The liquidator.** The liquidator agent edits files. The skills hand it a list of allowed files and then check `git diff --stat` against that list before they accept its work; the agent itself never stages or commits. Commits happen only through the skills, after the user agrees.
- **The lint catalog.** `radaway-instructions catalog` runs the repository's own `ruff` (through `uv run --frozen` when the repository has a `uv.lock`) or `node` with `eslint`, both from the repository under review. Run it only in repositories whose tooling you trust.

## Local working state

A report lives in `.radaway/<kind>/<stamp>-<label>/` at the root of the repository under review: `report.json` and `report.md`. Findings quote lines of code around each hit, and code can hold a secret; the report tool does not redact. When a report is created, the tool adds `.radaway/` to git's local exclude file (`info/exclude`), so the directory stays out of git without a commit, and a careless `git add -A` cannot ship it. Never commit it or move the exclusion into a tracked `.gitignore`. Reports never leave the machine unless you move them.

## Guidance for users

- Install updates from trusted repository releases, and review changes to hooks, scripts, executables and external-tool configuration.
- Run the plugin with the fewest privileges it needs. Don't give agent processes broad access to credentials, production infrastructure or unrelated files.
- Review requests to run commands, especially gate commands and anything that comes from untrusted content.
- Keep dependencies and the plugin current, and look into security advisories for the version you have installed.

Security tooling reduces exposure. It does not replace reviewing what executable plugin behavior does and which permissions it holds.
