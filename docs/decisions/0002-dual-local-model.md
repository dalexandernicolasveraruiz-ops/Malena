# ADR-0002: Separate action and conversation models

Status: accepted
Date: 2026-08-16

## Decision

Use FunctionGemma 270M as the trainable action model and
LFM2.5-1.2B-Instruct as the on-demand conversation model, subject to local
benchmark promotion.

## Rationale

One small model cannot simultaneously maximize function-call accuracy and
natural conversation. Separate roles keep action latency and training cost low.

## Consequence

Model arbitration is explicit and policy remains independent of both models.
