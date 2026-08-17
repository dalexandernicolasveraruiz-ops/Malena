# Skill Contract

A skill is the only runtime component permitted to perform a named side effect.

Every skill provides:

```text
name
description
risk
schema()
validate(arguments)
execute(validated_arguments)
```

Requirements:

- Names are stable dotted identifiers.
- Schemas reject unknown fields by default.
- Validation is deterministic and has no side effects.
- Execution receives only validated arguments.
- External commands use argv arrays, fixed executables, and timeouts.
- A model-specific parser never lives inside a skill.
- Risk reflects the worst possible valid invocation.
- New medium or high-risk skills require dedicated policy tests.
