---
task: TASK-017
agent: opencode-integration
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/cli.py
  - tests/integration/test_cli.py
---

# Handoff: TASK-017

## Goal and outcome

Complete interactive exact-call confirmation. `malena ask --confirm` displays
the validated tool, canonical arguments, expiry, and a 12-hex bound code. The
random one-shot token stays internal. Only an exact code reruns orchestration;
the lazy store opens on successful skill execution. Default use, wrong codes,
and EOF write nothing. Confirmed memories persist and recall across processes.

## Files changed

- `src/malena/cli.py`
- `tests/integration/test_cli.py`

## Contracts and decisions

- Implements the CLI side of exact confirmation without persisting challenge
  secrets or introducing a confirmation bypass.
- No ADR changed.

## Verification

- `python -m unittest -v tests.integration.test_cli`: 9 tests pass.
- `./bin/check`: 91 tests and architecture validation pass.

## Risks and unfinished work

- Noninteractive cross-process confirmation waits for the daemon and Unix
  socket; CLI challenges intentionally die with the process.
- Voice confirmation UX is not implemented.

## Integrator next step

Run an independent final review, refresh project documentation, and establish
the authorized Git baseline before model benchmarking.
