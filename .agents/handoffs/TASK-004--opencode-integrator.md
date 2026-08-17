---
task: TASK-004
agent: opencode-integrator
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - tools/agent_coordination.py
  - tests/unit/test_agent_coordination.py
  - docs/AGENT_WORKFLOW.md
  - AGENTS.md
---

# Handoff: TASK-004

## Goal and outcome

Harden cooperative multi-agent coordination. Claims now resolve through the
common Git directory, require known ready tasks and clean allowed scopes,
record their baseline and task digest, include handoff ownership, and verify
deletions as well as ordinary changes before release.

## Files changed

- `tools/agent_coordination.py`
- `tests/unit/test_agent_coordination.py`
- `AGENTS.md`
- `docs/AGENT_WORKFLOW.md`
- `.agents/templates/handoff.md`
- `.agents/tasks/TASK-004-coordination-hardening.toml`
- `bin/check`
- `.gitignore`

## Contracts and decisions

- Agent workflow strengthened without changing a runtime contract.
- Coordination remains cooperative and local to one Git common directory.

## Verification

- `PYTHONPATH="$(pwd):$(pwd)/src" python -m unittest -v tests.unit.test_agent_coordination`: 13 tests pass
- Worktree test: both worktrees resolve one coordination directory.
- Deletion test: deleted tracked path is included in verification.

## Risks and unfinished work

- Bootstrap claims are explicitly unverified because no Git baseline exists.
- Clones on separate machines need an external coordinator.
- Ownership and task graph validation will be tightened in the next governance task.

## Integrator next step

Release bootstrap claims, create a focused ownership/validator task, and run the
complete gate from outside the repository root.
