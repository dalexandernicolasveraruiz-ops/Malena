---
task: TASK-005
agent: opencode-governance
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - .agents/ownership.toml
  - .agents/tasks
  - tools/validate_architecture.py
  - tests/unit/test_architecture_validator.py
---

# Handoff: TASK-005

## Goal and outcome

Replace overlapping, partial governance with an exclusive ownership map and
strict validation. Every current source file has one owner; tasks are checked
against their owner's area, dependency graph, state, schema, and acceptance
criteria. Repository automations are also checked against registered skills.

## Files changed

- `.agents/ownership.toml`
- `.agents/tasks/TASK-002-ollama-adapter.toml`
- `.agents/tasks/TASK-003-voice-bridge.toml`
- `.agents/tasks/TASK-004-coordination-hardening.toml`
- `.agents/tasks/TASK-005-governance-integrity.toml`
- `.agents/tasks/TASK-006-confirmation-tokens.toml`
- `tools/validate_architecture.py`
- `tests/unit/test_architecture_validator.py`

## Contracts and decisions

- Contract files are owned exclusively by governance.
- Model benchmark reports are owned by adapters/evaluation.
- Voice integration now explicitly depends on confirmation tokens.
- No runtime contract text or accepted ADR changed.

## Verification

- `python tools/validate_architecture.py`: pass
- `python -m unittest -v tests.unit.test_architecture_validator`: 7 tests pass
- Ownership overlap, cycles, wrong-area tasks, and invalid states have regression tests.

## Risks and unfinished work

- The existing core orchestrator still imports the concrete skill registry; a
  dedicated core task must replace that dependency with the existing port.
- Normal Git verification remains unavailable until the baseline is committed.

## Integrator next step

Harden the runtime safety paths, including strict arguments, medium-risk memory,
dry-run behavior, automation parsing, and core dependency inversion.
