# Contributing

Read `AGENTS.md` before making changes. Human contributors may use the same
claim mechanism as agents to make parallel ownership visible.

## Development

Malena's runtime currently uses only the Python standard library.

```bash
./bin/malena doctor
./bin/check
```

Keep runtime machine-learning dependencies out of the main environment.
Training dependencies belong in an isolated Python 3.12 environment documented
under `training/`.

## Change types

- Behavior change: tests and relevant contract review required.
- Public contract change: ADR required.
- New dependency: ADR required.
- New skill: schema, validation, policy risk, unit tests required.
- New automation: only registered skill references are allowed.
- New model: benchmark report and rollback entry required.
