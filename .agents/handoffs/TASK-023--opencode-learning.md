---
task: TASK-023
agent: opencode-learning
base_commit: none-bootstrap
worktree: /home/nico/Downloads/malena
scopes:
  - src/malena/learning/intent_classifier.py
  - tests/unit/test_learning.py
---

# Handoff: TASK-023

## Goal and outcome

Replace closed-set confidence-only routing with evidence-based abstention.
Training requires approved no-action/clarify/deny examples. Prediction requires
posterior confidence, known n-gram coverage, and similarity to a same-label
approved exemplar; an equally close abstention exemplar vetoes action. Dangerous,
mixed-intent, and unrelated regression phrases now abstain. Unfitted artifacts
cannot reserve immutable paths; version 4 persists all thresholds and exemplars.

## Files changed

- `src/malena/learning/intent_classifier.py`
- `tests/unit/test_learning.py`

## Contracts and decisions

- Implements the dataset and dangerous-false-activation requirements in
  `docs/TRAINING.md`.
- Artifact schema advances to version 4 before any promoted artifact exists.

## Verification

- `python -m unittest -v tests.unit.test_learning`: 12 tests pass.
- `./bin/check`: 112 tests and architecture validation pass.

## Risks and unfinished work

- Thresholds remain candidate defaults; TASK-001 must calibrate them on held-out
  Spanish and ASR fixtures before production routing.
- Exemplars are private training data and must stay under protected XDG storage.

## Integrator next step

Refresh status and usage documentation, ignore bootstrap completion markers,
run final smoke tests, and establish the authorized Git baseline.
