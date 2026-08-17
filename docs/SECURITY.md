# Security Model

## Trust boundaries

Untrusted inputs include voice transcripts, user-provided files, model output,
web content, automation documents, and tool responses. The policy engine and
skill validators form the execution boundary.

## Risk levels

| Level | Example | MVP behavior |
|---|---|---|
| `read_only` | Time or system status | Execute |
| `low` | Open an application | Execute; durable audit pending |
| `medium` | Send data or alter persistent state | Exact confirmation |
| `high` | Delete data, privilege change | Deny |

## Invariants

- Models cannot construct shell strings for execution.
- Unknown tools and extra arguments are rejected.
- Paths are resolved and checked against configured roots.
- Confirmation is bound to a hash of tool name and canonical arguments.
- Confirmation expires and cannot authorize a modified call.
- Secrets are referenced by environment variable names, not prompt content.
- Raw audio is deleted after transcription unless explicit debug mode is active.
- Logs redact credentials, clipboard contents, and sensitive arguments.
- Training consumes only explicitly approved labels.
- Classifier action routes require confidence, known-feature coverage, a nearby
  approved action example, and no equally close abstention example.

## Current limitations

- CLI confirmation is process-local and binds one validated call. Actor/session
  identity and cross-process challenges require the future daemon.
- Durable audit events are required before exposing IPC, scheduled triggers, or
  additional data-changing skills.
- Model adapters are not enabled; their promotion requires the held-out Spanish
  and safety benchmark.
- Coordination is cooperative, host-local, and requires a reviewed Git baseline
  for normal verification.

## Threats considered

- Prompt injection attempting to bypass policy.
- Tool argument injection and path traversal.
- Accidental action caused by ASR errors.
- Malicious training examples or poisoned web content.
- A model update that regresses abstention.
- Two development agents silently changing one contract.

The architecture validator and multi-agent claim system reduce development
risk; they do not replace code review or runtime policy tests.
