---
task: TASK-022
agent: opencode-integration
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/cli.py
  - src/malena/config.py
  - tests/integration/test_cli.py
---

# Handoff: TASK-022

## Goal and outcome

Contain optional-state failures at the CLI boundary. Deterministic commands no
longer load automation files. Malformed TOML and corrupt SQLite return a generic
nonzero error without traceback or path disclosure. Path resolution honors XDG
defaults and rejects empty or relative MALENA, XDG, and automation overrides
before filesystem access.

## Files changed

- `src/malena/cli.py`
- `src/malena/config.py`
- `tests/integration/test_cli.py`

## Contracts and decisions

- Implements the core error-boundary and XDG data-location contracts.
- No ADR changed.

## Verification

- `python -m unittest -v tests.integration.test_cli`: 14 tests pass.
- `./bin/check`: 109 tests and architecture validation pass.

## Risks and unfinished work

- Generic CLI errors need structured local logging once redaction and audit
  storage exist.
- Explicit symlinked absolute XDG directories remain a supported user choice.

## Integrator next step

Strengthen out-of-domain classifier abstention and reject saving an unfitted
artifact before model integration.
