---
task: TASK-010
agent: opencode-automations
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/automations
  - tests/unit/test_automations.py
---

# Handoff: TASK-010

## Goal and outcome

Make automation documents and execution fail closed. TOML fields and types are
strict, arguments are immutable, all steps and declared risks are preflighted
before execution, preview is side-effect free, exceptions are translated, and
continued failures remain visible in the final failed result.

## Files changed

- `src/malena/automations/models.py`
- `src/malena/automations/registry.py`
- `src/malena/automations/engine.py`
- `tests/unit/test_automations.py`

## Contracts and decisions

- Implements `docs/contracts/AUTOMATIONS.md` without changing its interface goals.
- No ADR changed.

## Verification

- `python -m unittest -v tests.unit.test_automations`: 6 tests pass.
- `./bin/check`: 63 tests and architecture validation pass.

## Risks and unfinished work

- CLI must switch its automation dry-run branch to `AutomationEngine.preview`.
- Rollback steps and triggers remain future roadmap work.

## Integrator next step

Wire automation preview into integration, then harden learning data types and
artifact persistence.
