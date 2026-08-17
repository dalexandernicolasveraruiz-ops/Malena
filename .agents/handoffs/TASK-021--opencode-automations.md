---
task: TASK-021
agent: opencode-automations
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/automations/registry.py
  - tests/unit/test_automations.py
---

# Handoff: TASK-021

## Goal and outcome

Reject every automation phrase that becomes empty after the same normalization
used for matching. Punctuation-only definitions can no longer capture unrelated
punctuation-only requests.

## Files changed

- `src/malena/automations/registry.py`
- `tests/unit/test_automations.py`

## Contracts and decisions

- Enforces the existing unique, meaningful phrase requirement.
- No ADR changed.

## Verification

- `python -m unittest -v tests.unit.test_automations`: 7 tests pass.
- `./bin/check`: 104 tests and architecture validation pass.

## Risks and unfinished work

- None within phrase normalization; semantic similarity remains a future
  classifier concern and never bypasses policy.

## Integrator next step

Contain automation and database load failures at the CLI boundary.
