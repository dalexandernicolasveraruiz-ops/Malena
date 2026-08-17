---
task: TASK-025
agent: opencode-governance
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - tests/unit/test_agent_coordination.py
  - tools/agent_coordination.py
---

# Handoff: TASK-025

## Goal and outcome

Move initial history publication inside `archive_claim` rollback handling. If
atomic replace succeeds but history-directory `fsync` fails, the history file
is removed and release restores ready task, active claim, and marker state. A
retry now leaves exactly one released history record.

## Files changed

- `tools/agent_coordination.py`
- `tests/unit/test_agent_coordination.py`

## Contracts and decisions

- Strengthens recoverable release semantics without changing CLI commands.
- No runtime contract or ADR changed.

## Verification

- `python -m unittest -v tests.unit.test_agent_coordination`: 20 tests pass.
- `./bin/check`: 113 tests and architecture validation pass.

## Risks and unfinished work

- Abrupt power loss remains a filesystem recovery case; all capturable publish
  and archive exceptions now restore cooperative state.

## Integrator next step

Make classifier fitting transactional and add negation canaries before final gate.
