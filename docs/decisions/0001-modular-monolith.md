# ADR-0001: Modular monolith

Status: accepted
Date: 2026-08-16

## Decision

Malena begins as one Python application with internal module boundaries and
replaceable adapters.

## Rationale

The target machine has limited CPU resources. Multiple network services would
add failure modes and coordination cost without isolation benefits. Internal
contracts provide enough parallel development structure.

## Consequence

Modules may be extracted later only after measured need and a new ADR.
