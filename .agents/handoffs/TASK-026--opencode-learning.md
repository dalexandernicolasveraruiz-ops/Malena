---
task: TASK-026
agent: opencode-learning
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/learning/intent_classifier.py
  - tests/unit/test_learning.py
---

# Handoff: TASK-026

## Goal and outcome

Make `fit()` transactional by building candidate counters, vocabulary, and
exemplars locally and publishing only after the entire iterator and abstention
requirements pass. A failed initial fit remains unsaveable; a failed refit keeps
the prior complete model. Artifact exemplars must be normalized. Spanish
negation and destructive mixed-intent phrases are explicit no-action canaries.

## Files changed

- `src/malena/learning/intent_classifier.py`
- `tests/unit/test_learning.py`

## Contracts and decisions

- Implements all-or-nothing training-state publication and expands the safety
  canary set without enabling the classifier in runtime routing.
- No ADR changed.

## Verification

- `python -m unittest -v tests.unit.test_learning`: 15 tests pass.
- `./bin/check`: 116 tests and architecture validation pass.

## Risks and unfinished work

- Canaries reduce known false activations but do not prove generalization;
  TASK-001 must still require zero dangerous false activations before promotion.

## Integrator next step

Run the final post-release gate and obtain explicit authorization for the Git baseline.
