# Architecture

Architecture version: 1

## Principles

Malena is a modular monolith. A single process owns orchestration and policy,
while infrastructure is replaceable through narrow ports. This keeps local
deployment simple and prevents model, desktop, and database details from
becoming business rules.

The five non-negotiable properties are:

1. Local-first operation.
2. Typed and validated side effects.
3. Supervised and reversible learning.
4. Observable decisions and model versions.
5. Stable module contracts for parallel development.

## System context

```text
User
  |
  | text or Super+M voice
  v
Malena CLI / future daemon
  |
  +--> Voxtype adapter --------> local speech-to-text
  +--> Brain arbitration ------> deterministic route / classifier / models
  +--> Policy engine ----------> allow / confirm / deny
  +--> Skill registry ---------> typed local capabilities
  +--> Automation engine ------> ordered skill workflows
  +--> SQLite -----------------> memory, examples, audit metadata
  +--> Ollama -----------------> local FunctionGemma and LFM2.5
```

## Runtime request path

```text
Utterance
  -> normalize
  -> exact route and aliases
  -> trained intent classifier when available
  -> FunctionGemma proposal when needed
  -> schema validation
  -> policy decision
  -> optional confirmation
  -> skill or automation execution
  -> structured result
  -> LFM2.5 response when natural language is useful
  -> notification or future speech output
```

The first confident, valid route wins. A low-confidence route does not become
permission to guess. It becomes a clarification request.

## Modules

| Module | Responsibility | Must not do |
|---|---|---|
| `core` | Domain types, routing, policy, orchestration | Desktop or database I/O |
| `skills` | Validate and execute allowlisted capabilities | Parse model-specific text |
| `adapters` | Implement storage, models, voice, desktop, I/O | Change policy decisions |
| `automations` | Compose skills into declarative workflows | Execute raw shell strings |
| `learning` | Curate examples, train and evaluate routers | Execute user actions |
| `cli` / daemon | Compose components and present results | Contain business rules |

## Model architecture

Malena intentionally uses different models for different jobs.

| Layer | Implementation | Lifecycle |
|---|---|---|
| Known intent route | Character n-gram classifier | Retrained in seconds |
| Action proposal | FunctionGemma 270M | Periodic reviewed LoRA |
| Conversation | LFM2.5-1.2B-Instruct Q4_K_M | Loaded on demand |

Both language models are optional adapters. Core commands remain available
when Ollama is stopped. Context is capped at 4096 tokens even when a model
advertises a much larger window.

## Learning architecture

Learning has three distinct stores:

| Store | Content | Promotion |
|---|---|---|
| Memory | Explicit facts and preferences | Immediate and reversible |
| Intent examples | Approved utterance to intent labels | Fast classifier evaluation |
| Function dataset | Tools, utterances, expected calls | Held-out model evaluation |

An interaction is not a training example until the user approves the expected
behavior. Web content and model-generated labels never enter training without
review.

## Automation architecture

Automations are versioned TOML documents. Each step references a skill name and
typed arguments. The engine re-evaluates policy for the workflow and every
individual step. Adding a new primitive capability requires code and tests;
adding a new composition of existing capabilities does not.

## Data locations

Source code stays in this repository. Mutable and private data follows XDG:

```text
~/.config/malena/
~/.local/share/malena/malena.db
~/.local/share/malena/datasets/
~/.local/share/malena/models/
~/.local/share/malena/checkpoints/
~/.local/state/malena/
$XDG_RUNTIME_DIR/malena/
```

## Concurrency model

The runtime will use one orchestrator queue so two voice requests cannot race
to modify state. Agent development concurrency is governed separately by
atomic path claims described in `docs/AGENT_WORKFLOW.md`.

## Extension rule

Prefer a new adapter, skill, or automation over a conditional in the
orchestrator. Change a public contract only when an adapter cannot implement the
required behavior without lying about that contract; document that decision in
an ADR before implementation.
