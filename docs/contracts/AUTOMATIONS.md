# Automation Contract

An automation is a versioned declarative workflow. It contains metadata,
phrases, risk, and an ordered list of skill calls.

Requirements:

- Identifier and version are immutable once released.
- Phrases are unique after normalization.
- Every step references a registered skill.
- Arguments are validated by the skill at execution time.
- Workflow and step policy are both evaluated.
- Failure stops execution unless `continue_on_error` is explicit.
- Raw shell, Python expressions, and dynamic imports are forbidden.
- Future rollback steps must be explicit and independently validated.
