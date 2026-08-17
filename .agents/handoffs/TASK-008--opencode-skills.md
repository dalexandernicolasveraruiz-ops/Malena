---
task: TASK-008
agent: opencode-skills
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/skills
  - tests/unit/test_skills.py
---

# Handoff: TASK-008

## Goal and outcome

Make built-in skill schemas enforceable at runtime. Skills reject non-objects,
missing, extra, empty, and incorrectly typed fields without coercion. Memory
writes are medium risk. Omarchy is resolved before execution and subprocesses
use explicit argv, timeout, and `shell=False` without exposing stderr.

## Files changed

- `src/malena/skills/builtin.py`
- `tests/unit/test_skills.py`

## Contracts and decisions

- Implements `docs/contracts/SKILLS.md` and the persistent-state classification
  in `docs/SECURITY.md`.
- No ADR changed.

## Verification

- `python -m unittest -v tests.unit.test_skills`: 9 tests pass.
- `./bin/check`: 59 tests and architecture validation pass after TASK-009 aligned integration behavior.

## Risks and unfinished work

- Exact confirmation tokens remain TASK-006; medium actions currently stop at
  `requires_confirmation` and cannot yet be resumed.

## Integrator next step

Implement TASK-006 before exposing additional medium-risk skills.
