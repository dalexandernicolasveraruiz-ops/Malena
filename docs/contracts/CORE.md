# Core Contract

The core defines stable semantic objects. Infrastructure may construct these
objects but may not reinterpret their meaning.

## Utterance

An `Utterance` has a unique request ID, non-empty text, source, locale, and UTC
timestamp. Raw audio is not part of this object.

## Route

A `Route` is exactly one of:

- `tool`, with a `ToolCall`.
- `response`, with user-facing text.
- `unknown`, which must not cause a side effect.

Confidence is routing metadata, never authorization.

## ToolCall

A call contains a registered name and untrusted arguments. Arguments become
trusted only after the target skill validates them.

## ActionResult

An action returns success, a user-facing message, and optional structured data.
Exceptions must be translated at the boundary; raw infrastructure tracebacks do
not become assistant responses.

## AssistantResponse

Every response retains the request ID and route source for auditability.
