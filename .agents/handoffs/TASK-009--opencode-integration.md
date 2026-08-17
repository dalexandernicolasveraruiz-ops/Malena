---
task: TASK-009
agent: opencode-integration
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/cli.py
  - tests/integration/test_cli.py
---

# Handoff: TASK-009

## Goal and outcome

Align CLI behavior with policy outcomes. Read-only, unknown, dry-run, and
confirmation-pending commands no longer create SQLite state. Deterministic
routes take precedence over untrusted automation phrases, non-success outcomes
return nonzero, and automation step results are visible.

## Files changed

- `src/malena/cli.py`
- `tests/integration/test_cli.py`

## Contracts and decisions

- Implements existing core, automation, and security contracts.
- No ADR changed.

## Verification

- `python -m unittest -v tests.integration.test_cli`: 6 tests pass.
- `./bin/check`: 59 tests and architecture validation pass.

## Risks and unfinished work

- CLI storage selection is explicit but should become a reusable lazy adapter
  when the daemon is introduced.
- Automation dry-run validation belongs to automation hardening.

## Integrator next step

Make automation loading strict and preflight every step before executing the
first side effect.
