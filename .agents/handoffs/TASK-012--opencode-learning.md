---
task: TASK-012
agent: opencode-learning
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/learning
  - tests/unit/test_learning.py
---

# Handoff: TASK-012

## Goal and outcome

Fail closed on learning data and artifacts. Training examples validate exact
types, fields, labels, source, and timezone-aware timestamps; only boolean true
is approved. The classifier has a promotion threshold and abstains below it.
Version-2 artifacts load from a strict schema and save atomically as immutable
mode-0600 files with a returned SHA-256 digest.

## Files changed

- `src/malena/learning/examples.py`
- `src/malena/learning/intent_classifier.py`
- `tests/unit/test_learning.py`

## Contracts and decisions

- Implements supervised-learning and immutable-artifact requirements from
  `docs/TRAINING.md` and `docs/SECURITY.md`.
- Artifact format intentionally advances to version 2; no version-1 artifact
  has been shipped or persisted by this bootstrap project.

## Verification

- `python -m unittest -v tests.unit.test_learning`: 9 tests pass.
- `./bin/check`: 69 tests and architecture validation pass.

## Risks and unfinished work

- Artifact registry aliases and rollback commands are not implemented.
- The classifier is not yet composed into the production router.

## Integrator next step

Harden SQLite schema versioning, file permissions, history, and FTS query input.
