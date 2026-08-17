# Training

## Objective

Training teaches Malena to select registered actions and extract arguments from
the user's Spanish phrasing. It does not grant new capabilities or permissions.

## Data flywheel

```text
utterance
  -> proposal
  -> execution preview
  -> user accepts or corrects
  -> approved example
  -> dataset validation
  -> train/evaluation split
  -> candidate artifact
  -> held-out and safety evaluation
  -> promote or reject
```

## Fast classifier

The built-in character n-gram classifier handles repeated commands and common
speech-to-text variation. It is deliberately small, inspectable, and cheap to
retrain. It must abstain below its configured threshold.

## Function model

FunctionGemma 270M is the planned action model because it was designed for
task-specific function calling. The first local experiment will use:

```text
LoRA rank:             8
Maximum sequence:      512
Batch size:            1
Gradient accumulation: 8
Loss:                  completion only
Examples:              200 to 1000 approved samples
Environment:           isolated Python 3.12
```

The training process first benchmarks 25 to 50 steps and reports projected
duration. It runs with low process priority, requires AC power, writes resumable
checkpoints, and stops before memory or temperature limits are exceeded.

## Dataset requirements

- Balance tool classes.
- Include `no_action`, `clarify`, and `deny` examples.
- Include ambiguous requests and missing required arguments.
- Include accents removed and realistic Voxtype errors.
- Keep paraphrases derived from one template in the same split.
- Never train and evaluate on neighboring paraphrases.
- Preserve an immutable safety canary set.

## Promotion metrics

- Exact tool selection.
- Argument exact match and field F1.
- No-action precision.
- Clarification accuracy.
- Dangerous false activations, required value zero.
- P50 and P95 latency on the target laptop.
- Peak resident memory.

Artifacts are immutable and registered by content hash. Promotion updates an
alias; it never overwrites the previous model. Rollback is therefore immediate.
