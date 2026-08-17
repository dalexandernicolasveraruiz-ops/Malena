---
task: TASK-016
agent: opencode-storage
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/adapters/sqlite_memory.py
  - tests/unit/test_storage.py
---

# Handoff: TASK-016

## Goal and outcome

Add `LazySQLiteMemory`, a MemoryStore-compatible wrapper that validates inputs
but does not create a directory, database, schema, WAL, or lock until an
operation requires an existing store or performs the first write. Empty reads
and close remain disk-neutral.

## Files changed

- `src/malena/adapters/sqlite_memory.py`
- `tests/unit/test_storage.py`

## Contracts and decisions

- Preserves the storage contract while moving connection lifetime to an adapter
  concern rather than CLI routing heuristics.
- No ADR changed.

## Verification

- `python -m unittest -v tests.unit.test_storage`: 10 tests pass.
- `./bin/check`: 89 tests and architecture validation pass.

## Risks and unfinished work

- The wrapper is process-local and not a connection pool.
- A daemon should still own one long-lived writer connection.

## Integrator next step

Use the lazy adapter in CLI and compose interactive exact-call confirmation.
