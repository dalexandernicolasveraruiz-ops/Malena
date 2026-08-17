---
task: TASK-014
agent: opencode-governance
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - tools/agent_coordination.py
  - tools/validate_architecture.py
  - tests/unit/test_agent_coordination.py
  - tests/unit/test_architecture_validator.py
  - AGENTS.md
  - docs/AGENT_WORKFLOW.md
---

# Handoff: TASK-014

## Goal and outcome

Make architecture dependencies executable policy and remove manual task-state
edits. Validation now maps source imports to ownership areas, rejects undeclared
edges including core-to-skills, and requires runtime subprocesses to stay in
skills/adapters with timeout and `shell=False`. Release changes its verified
ready task to completed before archiving and restores the task if archival
fails.

## Files changed

- `tools/agent_coordination.py`
- `tools/validate_architecture.py`
- `tests/unit/test_agent_coordination.py`
- `tests/unit/test_architecture_validator.py`
- `AGENTS.md`
- `docs/AGENT_WORKFLOW.md`

## Contracts and decisions

- Agent workflow now forbids manual status transitions after implementation.
- Runtime contracts and accepted ADRs are unchanged.

## Verification

- `python -m unittest -v tests.unit.test_agent_coordination`: 14 tests pass.
- `python -m unittest -v tests.unit.test_architecture_validator`: 10 tests pass.
- `/home/nico/Downloads/malena/bin/check` from `/tmp/opencode`: 77 tests and architecture validation pass.

## Risks and unfinished work

- Filesystem operations cannot be a true multi-file transaction across power
  loss; task-first completion fails closed with the claim still active.
- Multi-machine clones still require an external coordinator.

## Integrator next step

Perform a fresh independent review, update project status, then request an
authorized baseline commit so normal claims and worktrees can begin.
