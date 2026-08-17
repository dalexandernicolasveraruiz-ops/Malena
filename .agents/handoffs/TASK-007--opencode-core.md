---
task: TASK-007
agent: opencode-core
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/core
  - tests/unit/test_core.py
---

# Handoff: TASK-007

## Goal and outcome

Harden routing and orchestration boundaries. Core now depends on a structural
skill catalog port, rejects malformed routes and mutable calls, abstains below
the configured tool confidence, preserves user text values, accepts Spanish
punctuation, and translates planner, validation, and execution failures.

## Files changed

- `src/malena/core/models.py`
- `src/malena/core/orchestrator.py`
- `src/malena/core/ports.py`
- `src/malena/core/router.py`
- `tests/unit/test_core.py`

## Contracts and decisions

- Implements existing core and skill boundary contracts.
- No accepted ADR changed.

## Verification

- `python -m unittest -v tests.unit.test_core`: 16 tests pass.
- `./bin/check`: 53 tests and architecture validation pass.

## Risks and unfinished work

- The classifier threshold is not wired into runtime configuration yet.
- Confirmation tokens remain TASK-006.

## Integrator next step

Make built-in skills strictly validate argument types and unknown fields, then
classify persistent memory writes as medium risk.
