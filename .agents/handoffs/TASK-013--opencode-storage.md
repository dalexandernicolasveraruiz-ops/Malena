---
task: TASK-013
agent: opencode-storage
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/adapters/sqlite_memory.py
  - tests/unit/test_storage.py
---

# Handoff: TASK-013

## Goal and outcome

Make explicit memory private, migratable, and reversible. SQLite now migrates
legacy schema version zero through monotonic versions, rejects future schemas,
records every replaced value, restores the previous value, enforces private
directory/database/sidecar modes, and converts FTS input to bounded quoted
terms.

## Files changed

- `src/malena/adapters/sqlite_memory.py`
- `tests/unit/test_storage.py`

## Contracts and decisions

- Implements migration and reversibility requirements in
  `docs/contracts/STORAGE.md`.
- Existing unversioned bootstrap databases are a concrete compatibility case
  and migrate without data loss.

## Verification

- `python -m unittest -v tests.unit.test_storage`: 6 tests pass.
- `./bin/check`: 73 tests and architecture validation pass.

## Risks and unfinished work

- Concurrent migration by multiple daemon processes is not supported; the
  planned daemon must remain the single writer.
- User-facing export, delete, and restore commands are not wired into skills.

## Integrator next step

Update governance enforcement for the now-removed core-to-skills dependency and
make task completion an atomic coordinator operation.
