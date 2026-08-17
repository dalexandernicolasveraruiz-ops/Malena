---
task: TASK-020
agent: opencode-skills
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/skills/builtin.py
  - tests/unit/test_skills.py
---

# Handoff: TASK-020

## Goal and outcome

Canonicalize memory fields with NFKC inside skill validation, before the
orchestrator freezes, displays, and hashes the call. Compatibility characters
therefore cannot be confirmed as one value and persisted as another. Ordinary
Spanish accents and case remain unchanged.

## Files changed

- `src/malena/skills/builtin.py`
- `tests/unit/test_skills.py`

## Contracts and decisions

- Tightens the existing exact-call confirmation contract without changing its API.
- No ADR changed.

## Verification

- `python -m unittest -v tests.unit.test_skills`: 10 tests pass.
- `./bin/check`: 103 tests and architecture validation pass.

## Risks and unfinished work

- Canonical key collision is now visible before confirmation but remains an
  intentional property of normalized memory lookup.

## Integrator next step

Reject automation phrases that normalize to empty and contain CLI load errors.
