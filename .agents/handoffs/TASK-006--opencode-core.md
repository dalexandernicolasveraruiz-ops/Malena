---
task: TASK-006
agent: opencode-core
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/core/confirmation.py
  - tests/unit/test_confirmation.py
---

# Handoff: TASK-006

## Goal and outcome

Implement the exact-call confirmation primitive. Challenges use cryptographic
random tokens and SHA-256 over canonical tool name and arguments. Tokens expire,
are bounded in memory, and are consumed on the first attempt, including a
mismatched-call attempt. Comparison is constant-time.

## Files changed

- `src/malena/core/confirmation.py`
- `tests/unit/test_confirmation.py`

## Contracts and decisions

- Implements the confirmation invariant in `docs/SECURITY.md`.
- No contract shape or ADR changed.

## Verification

- `python -m unittest -v tests.unit.test_confirmation`: 5 tests pass.
- `./bin/check`: 82 tests and architecture validation pass.

## Risks and unfinished work

- The manager is intentionally in-memory; cross-process confirmation belongs to
  the future daemon/runtime adapter.
- Orchestrator and interactive CLI composition are not part of this core task.

## Integrator next step

Integrate challenge issuance and consumption into orchestrator responses, then
add an exact interactive CLI confirmation flow.
