---
task: TASK-019
agent: opencode-storage
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/adapters/sqlite_memory.py
  - tests/unit/test_storage.py
---

# Handoff: TASK-019

## Goal and outcome

Make logical reads physically read-only. Lazy queries open SQLite with
`mode=ro`, perform no migration or journal-mode change, and reject legacy
schemas with `MigrationRequiredError`. First writes reopen read-write and
migrate. FTS rebuild, schema objects, and version advancement now share explicit
transactions; failure rolls back to a retryable prior version.

## Files changed

- `src/malena/adapters/sqlite_memory.py`
- `tests/unit/test_storage.py`

## Contracts and decisions

- Read-only risk now matches actual database behavior.
- Legacy compatibility remains available on the first confirmed write rather
  than occurring silently during a query.

## Verification

- `python -m unittest -v tests.unit.test_storage`: 13 tests pass.
- `./bin/check`: 102 tests and architecture validation pass.

## Risks and unfinished work

- A user-facing explicit migration command is not yet available; legacy reads
  fail safely until a confirmed write or maintenance command migrates the DB.

## Integrator next step

Canonicalize confirmed memory fields before hashing and persistence, then
contain CLI configuration and automation-load errors.
