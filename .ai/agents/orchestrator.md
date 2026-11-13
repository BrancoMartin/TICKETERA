# Orchestration (optional) — Ticketing Platform

This document is **optional guidance**. OpenCode is the primary environment and the default workflow is sequential: one model completes a bounded task, the result is verified, and the owner may then select another model.

Use this guide only when the owner decides to split work across models, subagents, or parallel workers.

## 1. Source of truth

- `.specify/memory/constitution.md` (v1.1.0, amended 2026-10-29).
- `.ai/agent-rules.md`.
- `.ai/context-protocol.md`.
- `specs/002-multi-evento/` (spec, plan, data model, contracts, tasks, decisions).

`specs/001-compra-entrada/` is the preserved history of the original project. It is read-only and **not** the implementation authority.

The blocking gates are defined only in `specs/002-multi-evento/decisions.md` §5.

## 2. How work is divided

The owner decides the split. There is no mandatory assignment of backend, frontend, and infrastructure to different tools or agents.

Typical bounded units:

- one task from `tasks.md`, with its acceptance criteria;
- one document or contract section;
- one test suite;
- one review pass.

If the work is not split, a single model performs all of it in order.

## 3. Optional specializations

These are aids, not fixed roles:

- backend: `.ai/agents/backend.md`
- frontend: `.ai/agents/frontend.md`
- infrastructure: `.ai/agents/infra.md`
- review: `.ai/agents/reviewer.md`
- testing: `.ai/agents/tester.md`

## 4. Coordination rules

- Communicate through artifacts (`specs/`, `tasks.md`, `.ai/`, commits), not hidden assumptions.
- One worker per file at a time. Do not edit the same file concurrently.
- If worktrees are used, each worker stays in its own worktree.
- Before starting: identify the task, its dependencies, and its gate.
- After finishing: report what changed, what was validated, and what remains blocked.
- Critical changes require relevant automated tests and, when possible and useful, an additional review by another model.
- Ask the owner before destructive changes, important decisions, or deployments. Models may recommend but never approve.

## 5. Handoff note (when alternating models)

A handoff should state:

1. task identifier and objective;
2. files changed and why;
3. validations run (or explicitly not run);
4. open questions and pending decisions;
5. the next smallest safe step.
