# Project Status

Last architecture review: 2026-08-16
Architecture version: 1
Current phase: reviewed foundation, Git baseline pending

## Stable decisions

- Modular monolith in Python for orchestration and safety.
- SQLite FTS5 for explicit memory and training metadata.
- FunctionGemma 270M is the planned trainable action model.
- LFM2.5-1.2B-Instruct is the planned on-demand conversation model.
- Ollama CPU is the planned local inference runtime.
- Voxtype is the planned Spanish speech-to-text adapter.
- Automations are declarative workflows composed from registered skills.

## Implemented

- Domain types, deterministic router, policy engine, orchestrator.
- Built-in clock, system, memory, help, and application skills.
- Lazy SQLite memory with read-only queries, transactional migrations, history,
  restore, FTS5, and private permissions.
- Trainable character n-gram classifier with strict approved data, no-action
  examples, feature coverage, nearest-example veto, and immutable artifacts.
- Strict automation schema, registry, full preflight, preview, and sequential engine.
- Exact-call confirmation tokens with expiry, one-shot consumption, and an
  interactive CLI flow for medium-risk memory writes.
- CLI error boundary, XDG paths, doctor, deterministic commands, and dry-run.
- Passing unit/integration suite and an executable architecture validator.
- Shared worktree claims, task ownership, completion markers, strict handoffs,
  dependency checks, and recoverable release coordination.

## Not implemented

- Ollama adapter and local model benchmark.
- FunctionGemma dataset formatter and LoRA trainer.
- Voice bridge, daemon, Unix socket, and `Super+M` integration.
- Audit event store and actor/session identity for future IPC.
- Piper text-to-speech adapter.
- Workflow rollback and scheduled triggers.
- Reviewed Git baseline commit; all work to date is explicitly bootstrap-unverified.

## Integration order

1. Obtain user authorization and commit this reviewed baseline.
2. Benchmark local models on Spanish action fixtures.
3. Implement the Ollama planner adapter behind the model contract.
4. Add audit events and model promotion/rollback metadata.
5. Add the daemon, Unix socket, and cross-process confirmation identity.
6. Add the Voxtype bridge and `Super+M` only after daemon tests pass.
7. Integrate additional Omarchy skills through typed policy contracts.

Agents must update this file only under a `governance` claim and only when a
milestone changes, not for routine task progress.
