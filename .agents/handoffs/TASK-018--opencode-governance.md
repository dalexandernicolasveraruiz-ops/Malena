---
task: TASK-018
agent: opencode-governance
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - .agents/tasks/TASK-018-coordination-finalization.toml
  - AGENTS.md
  - docs/AGENT_WORKFLOW.md
  - tests/unit/test_agent_coordination.py
  - tests/unit/test_architecture_validator.py
  - tools/agent_coordination.py
  - tools/validate_architecture.py
---

# Handoff: TASK-018

## Goal and outcome

Close the reproducible coordination races from final review. Shared completion
markers block stale branches, one worktree can hold only one claim, and partial
archive exceptions restore claim, task, history, and marker state. Handoffs now
require matching frontmatter and nonempty sections. Verify requires an agent.
Architecture validation resolves relative/package imports, subprocess aliases,
and rejects completed tasks whose dependencies remain incomplete.

## Files changed

- `tools/agent_coordination.py`
- `tools/validate_architecture.py`
- `tests/unit/test_agent_coordination.py`
- `tests/unit/test_architecture_validator.py`
- `AGENTS.md`
- `docs/AGENT_WORKFLOW.md`
- `.agents/tasks/TASK-018-coordination-finalization.toml`

## Contracts and decisions

- Completion state is host-local shared coordination state, separate from each
  worktree's tracked task copy.
- Parallel agents now require separate worktrees rather than merely preferring them.

## Verification

- `python -m unittest -v tests.unit.test_agent_coordination`: 19 tests pass.
- `python -m unittest -v tests.unit.test_architecture_validator`: 13 tests pass.
- `/home/nico/Downloads/malena/bin/check` from `/tmp/opencode`: 99 tests and architecture validation pass.

## Risks and unfinished work

- No filesystem protocol can make a power loss across multiple files fully
  transactional; recoverable exceptions are covered and crash state fails closed.
- Cross-machine clones still need an external coordinator.

## Integrator next step

Resolve the remaining storage and input-normalization findings, refresh project
status, and request authorization for the first Git baseline commit.
