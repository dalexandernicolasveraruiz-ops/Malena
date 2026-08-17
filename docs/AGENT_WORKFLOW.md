# Agent Workflow

`AGENTS.md` contains mandatory policy. This document explains the operating
procedure for multiple agents.

## Roles

| Role | Responsibility |
|---|---|
| Integrator | Splits work, owns cross-area contracts, reviews handoffs |
| Implementer | Works inside one claimed scope and adds focused tests |
| Reviewer | Reviews behavior and risk without rewriting unrelated code |
| Evaluator | Runs benchmarks and records reproducible reports |

One agent may hold multiple roles sequentially, not invisibly at the same time.

## Start

```bash
./bin/agent status
./bin/agent claim TASK-001 --agent model-evaluator \
  --scope tools/benchmark_models.py \
  --scope tests/fixtures/model_benchmark \
  --scope docs/reports/local-model-benchmark.md
```

The command validates the task, dependencies, clean baseline, and allowed
paths. It then uses a file lock and checks parent-child overlap before creating
a claim. State lives under `<git-common-dir>/malena-coordination/`, so all
worktrees share one lock without tracking mutable claim files.

Before the first baseline only, the integrator may use `--bootstrap`. No normal
agent starts until those bootstrap claims are archived and the baseline exists.

## Work

Read the task specification under `.agents/tasks/`, then inspect only the
relevant contracts and code. Long-running agents should refresh their claim:

```bash
./bin/agent heartbeat TASK-001 --agent model-evaluator
```

Claims do not expire automatically. Automatic expiry could permit two agents to
edit the same path after a slow or disconnected worker resumes. Use `abandon`
with a recorded reason for work that will not be completed; never steal it.

## Verify

```bash
./bin/check
./bin/agent verify --agent model-evaluator
```

`agent verify` rejects operation without a baseline commit. It compares the
current commit, index, worktree, deleted files, type changes, and untracked
files against the commit recorded when the scope was claimed.

## Handoff

Copy `.agents/templates/handoff.md` to a task-specific path and complete every
section. Handoffs describe facts, tests, and risks; they are not progress logs.

```text
.agents/handoffs/TASK-001--model-evaluator.md
```

The handoff path is claimed automatically. Release only after it contains all
required sections; release runs scope verification again and changes the task
from `ready` to `completed` before archiving the claim. A shared completion
marker prevents stale branches from reclaiming it:

```bash
./bin/agent release TASK-001 --agent model-evaluator
```

## Parallel layout

After a reviewed baseline commit exists, use one git worktree per agent. The
coordinator rejects a second claim from the same worktree. Worktrees isolate
indexes and untracked files, while claims under the
common Git directory isolate architectural ownership. Neither mechanism
replaces the other. Clones on different machines require an external
coordinator; this file-lock protocol is host-local and cooperative.

Recommended task split:

```text
Agent A: model benchmark fixtures and report
Agent B: confirmation-token domain design
Agent C: voice bridge research and contract tests
Integrator: contract changes and final composition
```

Do not parallelize tasks when one changes an interface consumed by the other.
Complete the contract task first, then start its dependents.
