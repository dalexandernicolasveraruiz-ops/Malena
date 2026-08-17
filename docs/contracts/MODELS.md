# Model Contract

A planner receives an `Utterance` and tool schemas, then returns a `Route`. It
cannot access the skill registry executor or policy internals.

## Local defaults

| Role | Model |
|---|---|
| Action proposal | FunctionGemma 270M |
| Conversation | LFM2.5-1.2B-Instruct Q4_K_M |

## Adapter requirements

- Loopback-only Ollama endpoint by default.
- Request and response timeouts.
- Bounded context and output tokens.
- Strict parser for tool name and argument object.
- Unknown, malformed, or multiple unsupported calls become `unknown`.
- No tool execution inside the adapter.
- Model tag and content hash recorded with evaluations.
- Network failure falls back to deterministic offline behavior.

Vendor benchmark scores are candidate-selection evidence, not promotion
evidence. Final selection requires the local Spanish benchmark.
