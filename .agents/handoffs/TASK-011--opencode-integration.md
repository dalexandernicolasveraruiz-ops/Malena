---
task: TASK-011
agent: opencode-integration
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/cli.py
  - tests/integration/test_cli.py
---

# Handoff: TASK-011

## Goal and outcome

Use the automation engine's real preflight for CLI dry-run. Preview now checks
policy, skill registration, risk, and typed arguments, prints every proposed
step, returns failure for invalid workflows, and performs no execution or
persistent database creation.

## Files changed

- `src/malena/cli.py`
- `tests/integration/test_cli.py`

## Contracts and decisions

- Implements the existing automation preview semantics.
- No contract or ADR changed.

## Verification

- `python -m unittest -v tests.integration.test_cli`: 7 tests pass.
- `./bin/check`: 64 tests and architecture validation pass.

## Risks and unfinished work

- Confirmation-pending automations currently use the generic nonzero automation
  exit code rather than a dedicated confirmation code.

## Integrator next step

Validate learning example types and make classifier artifacts atomic and
version-safe.
