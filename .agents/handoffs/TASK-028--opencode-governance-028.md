---
task: TASK-028
agent: opencode-governance-028
base_commit: 274cbdab6ed6b750bd57bdaff41ea580488731c1
worktree: /home/nico/Downloads/malena-task-028-governance
scopes:
  - .agents/ownership.toml
  - .agents/tasks/TASK-001-local-model-benchmark.toml
---

# Handoff: TASK-028

## Goal and outcome

Goal: amend the TASK-001 specification to pin candidate artifacts, a reproducible protocol, and ownership of the focused test, without executing the benchmark yet.

Outcome: TASK-001 now fixes the three candidate artifacts (Action A `functiongemma:270m-it-q8_0`, Action B `hf.co/LiquidAI/LFM2.5-350M-GGUF:Q4_K_M`, Conversation `hf.co/LiquidAI/LFM2.5-1.2B-Instruct-GGUF:Q4_K_M`), separates the COMMON RUNTIME ENVELOPE from ROLE-SPECIFIC FUNCTIONAL SUITES, requires an unambiguous memory methodology (exact process/source, never conflating benchmark client with model runner) and runtime-derived backend/offload evidence, and stays a benchmark rather than promotion. The benchmark itself was not executed.

## Files changed

- `.agents/tasks/TASK-001-local-model-benchmark.toml`: goal, allowed_paths (added `tests/unit/test_benchmark_models.py`), and acceptance rewritten; `id`, `status = "ready"`, `area = "adapters"`, and `depends_on = []` unchanged.
- `.agents/ownership.toml`: added exactly `tests/unit/test_benchmark_models.py` to the `adapters` area paths; no other ownership changed.
- `.agents/handoffs/TASK-028--opencode-governance-028.md`: this handoff (included in claim scopes).

## Contracts and decisions

None. No ADR was required: the amendment only pins candidates, protocol requirements, and ownership within the existing TASK-001 contract.

## Verification

- `PYTHONDONTWRITEBYTECODE=1 ./bin/check`: Ran 116 tests, OK, Architecture validation passed, exit 0.
- `./bin/agent verify --agent opencode-governance-028`: Coordination state is valid, exit 0 (run twice: before and after handoff creation).
- `git diff --check`: exit 0.
- Working tree delta: exactly two modified files (`TASK-001-local-model-benchmark.toml`, `ownership.toml`) plus this handoff; TASK-028 spec unchanged and still `status = "ready"`.

## Risks and unfinished work

- TASK-028 is not released yet: no completion marker, no status flip, no commit.
- Ollama was not installed, no model was downloaded, and the benchmark was not executed: the benchmark contract is amended, not run.
- TASK-001 remains `ready` with no formal dependency; it becomes claimable only after TASK-028 is released, integrated into a clean `main`, and the resulting HEAD is used as the base.

## Integrator next step

Before release, TASK-028 remains `status = "ready"`. Execute `./bin/agent release TASK-028 --agent opencode-governance-028`; the release will add the TASK-028 status flip from `ready` to `completed`. After the release there will be exactly four versioned files to review and commit: `.agents/tasks/TASK-028-benchmark-spec-amendment.toml`, `.agents/tasks/TASK-001-local-model-benchmark.toml`, `.agents/ownership.toml`, and `.agents/handoffs/TASK-028--opencode-governance-028.md`. Integrate those changes into `main` so the clean HEAD contains the amendment; only then consider claiming TASK-001.