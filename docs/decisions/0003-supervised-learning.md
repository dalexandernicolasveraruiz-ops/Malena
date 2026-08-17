# ADR-0003: Supervised learning only

Status: accepted
Date: 2026-08-16

## Decision

Only explicit user approval turns an interaction into memory or training data.

## Rationale

Automatic learning can reinforce ASR mistakes, model hallucinations, malicious
content, and accidental commands.

## Consequence

Learning may be slower, but every example is attributable, reviewable, and
deletable.
