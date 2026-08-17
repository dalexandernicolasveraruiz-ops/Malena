# ADR-0004: Allowlisted automation primitives

Status: accepted
Date: 2026-08-16

## Decision

Models and automation documents may invoke registered skills only. They cannot
execute arbitrary shell or generate executable source at runtime.

## Rationale

Natural-language models are untrusted planners. Typed skills provide validation,
policy classification, testability, and audit boundaries.

## Consequence

New primitive capabilities require code review. New compositions of existing
skills remain lightweight TOML changes.
