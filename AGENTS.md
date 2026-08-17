# Malena Agent Constitution

This file is the mandatory entry point for every coding agent. Its rules apply
to the entire repository. More specific `AGENTS.md` files may add constraints
inside a subdirectory, but they may not weaken these rules.

## Mission

Build Malena as a coherent, local-first assistant. Preserve these invariants:

1. Models propose typed tool calls; they never execute shell text.
2. Every side effect passes through the policy engine and a registered skill.
3. Learning is supervised, versioned, measurable, and reversible.
4. Core behavior works offline. Network providers are optional adapters.
5. Runtime data and secrets never enter the repository.
6. Existing user or agent changes are never reverted without explicit consent.

## Mandatory Read Order

Before editing anything, read in this order:

1. `AGENTS.md`
2. `PROJECT_STATUS.md`
3. `docs/ARCHITECTURE.md`
4. The contract under `docs/contracts/` for the area you will change
5. Relevant records under `docs/decisions/`
6. `./bin/agent status`
7. `git status` and the relevant diff

## Claim Before Edit

Every agent needs a unique identifier, a ready task specification, a clean Git
baseline, and one atomic scope claim. Claims are stored under the common Git
directory so all worktrees see the same lock and ownership state.

```bash
./bin/agent claim TASK-123 \
  --agent agent-name \
  --scope src/malena/learning \
  --scope tests/unit/test_intent_classifier.py
```

Rules:

- A task must exist under `.agents/tasks/`, have `status = "ready"`, and have
  completed dependencies.
- Do not edit before the claim succeeds.
- Claim the smallest useful set of repository-relative paths.
- Every scope must be inside the task's `allowed_paths`.
- Parent and child paths conflict intentionally.
- One agent may hold only one active claim. Agent identifiers are unique active
  worker identities, not reusable role names.
- One worktree may hold only one active claim. Parallel agents require separate
  worktrees; this is enforced, not merely recommended.
- A stale claim is still valid. Never steal it; ask the integrator.
- Do not modify files outside your claim, even for convenient cleanup.
- Run `./bin/agent heartbeat TASK-123 --agent agent-name` during long work.
- The task-specific handoff path is included in the claim automatically.
- Release only after tests and a written handoff; release repeats scope
  verification, atomically marks the task completed, and then archives the
  claim. Completion is also recorded under the common Git directory so a stale
  worktree cannot reclaim the task. Do not edit task status manually.

Only the integrator establishing the first baseline may use `--bootstrap`.
Bootstrap claims cannot pass normal changed-file verification and must be
released with `--bootstrap` before the initial Git repository is created.

The integrator may create one new task specification before claiming it; this
is the sole pre-claim source edit. The new file must use an unused task ID,
must not overlap another agent's active scope, and must pass the architecture
validator before implementation begins.

## Ownership Boundaries

The canonical area map is `.agents/ownership.toml`.

- `core`: domain types, routing, orchestration, and policy contracts.
- `skills`: allowlisted capabilities and their argument validation.
- `adapters`: SQLite, model runtimes, desktop APIs, voice, and I/O.
- `automations`: declarative workflows built from skills.
- `learning`: examples, classifiers, datasets, evaluation, and promotion.
- `integration`: CLI, services, Omarchy, Voxtype, and system wiring.
- `governance`: architecture, contracts, ADRs, and agent protocol.

An agent working in one area must not silently alter another. If a contract
must change, stop and create or update an ADR under a separate governance
claim. Contract changes require an integrator review.

## Parallel Work Rules

- Prefer one agent per independent area and one integrator for cross-cutting work.
- Never have two agents edit the same file.
- New behavior starts from a contract or test, not an undocumented convention.
- Keep public interfaces stable while another task depends on them.
- Communicate dependencies through task specs and handoffs, not assumptions.
- Do not reformat unrelated files.
- Do not rename or move shared modules while parallel tasks are active.
- Do not add dependencies without an ADR and governance claim.
- Do not edit generated or runtime data to solve source problems.

## Architectural Dependency Rules

- `core` must not depend on desktop, database, model runtime, or network code.
- `adapters` implement ports declared by the core.
- `skills` may use core types and injected ports, never model-specific output.
- `learning` may produce planner artifacts but may not execute skills.
- `automations` reference registered skill names, never raw shell commands.
- CLI and future daemon compose modules; business rules do not live there.
- Use `subprocess` only in explicit adapters or skills, always argv lists,
  timeouts, and `shell=False`.

## Safety Rules

- High-risk actions remain disabled in the MVP.
- Medium-risk actions require confirmation bound to the exact call and arguments.
- Never trust confidence emitted by an LLM as a security decision.
- Reject unknown tools, extra arguments, path traversal, and unsupported schemes.
- Never store raw audio by default.
- Never place credentials in code, TOML examples, logs, tests, or handoffs.
- A model update is promoted only after held-out safety evaluation and rollback setup.

## Required Verification

Before handoff:

```bash
./bin/check
./bin/agent verify --agent agent-name
```

Add focused tests for changed behavior. Do not weaken or delete a failing test
to make a task pass. If a test exposes an invalid contract, escalate it.

## Handoff

Create `.agents/handoffs/<task>--<agent>.md` containing:

- Goal and outcome
- Files changed
- Contracts or ADRs affected
- Commands and tests run
- Known risks or unfinished work
- Exact next step for the integrator

Then release the claim:

```bash
./bin/agent release TASK-123 --agent agent-name
```

## Git Discipline

- Inspect status and diff before and after work.
- Never reset, clean, checkout, or revert changes you did not create.
- Do not commit, amend, rebase, merge, or push unless explicitly requested.
- After a baseline commit exists, separate git worktrees are recommended for
  parallel agents. Claims and their lock are shared through the common Git
  directory; source changes and indexes remain isolated per worktree.

## Conflict Resolution

When code, contract, and task instructions disagree, use this priority:

1. User instruction
2. Root `AGENTS.md`
3. Accepted ADRs and contracts
4. Task specification
5. Existing implementation

Stop and ask the integrator when the conflict cannot be resolved without
changing a higher-priority source.
