---
task: FOUNDATION-001
agent: opencode-integrator
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/cli.py
  - tests/integration/test_cli.py
  - PROJECT_STATUS.md
---

# Handoff: FOUNDATION-001

## Goal and outcome

Bootstrap the executable Malena foundation and connect declarative
automations to the text CLI. The CLI now matches the example automation and
honors `--dry-run`; broader runtime hardening remains a separate task.

## Files changed

- `src/malena/cli.py`
- `tests/integration/test_cli.py`
- Foundational repository files created before claims were available

## Contracts and decisions

- Initial architecture and contracts were established as bootstrap artifacts.
- No accepted ADR was changed after the runtime wiring.

## Verification

- `PYTHONPATH=src python -m unittest -v tests.integration.test_cli`: pass
- `./bin/malena ask "resumen de la manana"`: pass

## Risks and unfinished work

- This bootstrap claim predates Git and cannot prove changed-file ownership.
- Runtime security findings are assigned to the next hardening task.

## Integrator next step

Harden policy, validation, error handling, and read-only dry-run behavior before
adding model or voice adapters.
