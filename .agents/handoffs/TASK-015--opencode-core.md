---
task: TASK-015
agent: opencode-core
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/core
  - tests/unit/test_core.py
---

# Handoff: TASK-015

## Goal and outcome

Integrate exact confirmation into orchestration. Validated arguments are frozen
into the call that is hashed, exposed, and eventually executed. Medium-risk
calls issue challenge metadata; an identical reroute plus a valid one-shot token
executes. Mismatch, expiry, or reuse executes nothing and issues a fresh token.
Dry-run remains side-effect free without requiring confirmation.

## Files changed

- `src/malena/core/models.py`
- `src/malena/core/orchestrator.py`
- `tests/unit/test_core.py`

## Contracts and decisions

- Extends `AssistantResponse` with explicit confirmation token and expiry
  metadata while preserving the existing safety contract.
- No ADR changed.

## Verification

- `python -m unittest -v tests.unit.test_core`: 19 tests pass.
- `./bin/check`: 85 tests and architecture validation pass.

## Risks and unfinished work

- A process restart invalidates in-memory challenges by design.
- The CLI still needs to compose a manager and obtain exact user consent.

## Integrator next step

Add interactive CLI confirmation that displays canonical tool arguments and
requires the user to type the generated token before persistence.
