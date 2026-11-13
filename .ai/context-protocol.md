# Plataforma de Ticketing Multi-Evento — Context Protocol

## Purpose

This file defines how AI agents must load project context.

The goal is to minimize token usage while preserving correctness.

Agents MUST NOT read the entire repository, all specifications, or all documentation by default.

---

# 1. Source of Truth Hierarchy

When information conflicts, use this priority order:

1. `.specify/memory/constitution.md` (project constitution, versioned; currently v1.1.0, ratified 2026-09-04, amended 2026-10-29).
2. `.ai/agent-rules.md` (agent operating rules, always subject to the constitution).
3. Relevant specification in `specs/` (for example `specs/002-multi-evento/spec.md`).
4. Relevant project architecture documentation.
5. Relevant task in `tasks.md`.
6. Existing implementation.
7. Other documentation.
8. Agent assumptions.

Notes:

- The constitution exists in the repository at `.specify/memory/constitution.md`. Do not claim it is missing and do not recreate it from memory.
- Constitutional amendment B-01 (multi-evento scope) is **applied in this copy** (v1.1.0). It does not approve commercial or technical decisions: B-02, B-03 and B-05..B-08 and D-01..D-04, D-06..D-09 and D-14..D-19 remain open in `specs/002-multi-evento/decisions.md`; B-04 and D-11 were approved on 2026-11-06, and D-10, D-13 and D-20..D-23 are resolved.
- If a specification conflicts with the constitution, the conflict MUST be reported and cannot be resolved unilaterally by an agent.

Agents MUST NOT override a specification based on assumptions.

---

# 2. Context Loading Protocol

Before modifying code, the agent MUST:

### Step 1 — Read global rules

Read:

```text
.ai/agent-rules.md
```

### Step 2 — Identify the task

Read only the task currently being executed.

If the task comes from `tasks.md`, locate the specific task instead of reading unrelated tasks.

### Step 3 — Identify relevant specification

Read only the specification directly related to the task.

Do NOT load every file inside:

```text
specs/
```

### Step 4 — Identify relevant architecture

Read:

```text
specs/002-multi-evento/plan.md
```

(the architecture sections) only when the task involves architectural decisions, cross-module changes, database structure, APIs, infrastructure, or system boundaries.

`.ai/architecture.md` is a **derived summary**, not a source of truth; the canonical architecture is `plan.md` plus `data-model.md`. Do not treat the summary as authoritative and do not invent architecture: use `plan.md` and report the gap if information is missing.

### Step 5 — Inspect relevant code

Search for the implementation related to the task.

Agents MUST prefer targeted search over reading large directories.

### Step 6 — Implement

Modify only the files necessary to complete the task.

### Step 7 — Validate

Run the tests, checks, linters, or build commands relevant to the modified area.

---

# 3. Token Efficiency Rules

Agents MUST:

- Read only relevant files.
- Search before reading large files.
- Avoid reading entire directories.
- Avoid rereading unchanged files.
- Reuse previously established context.
- Prefer targeted file ranges when possible.
- Avoid loading unrelated specifications.
- Avoid repeating the entire project context in prompts.

Agents MUST NOT:

- Read the entire repository before starting.
- Read every specification automatically.
- Read every documentation file automatically.
- Dump large files into context unnecessarily.
- Reconstruct architecture from scratch when the architecture sections of `specs/002-multi-evento/plan.md` already contain it.

---

# 4. Task Scope

Every task MUST have a defined scope.

Before editing, identify:

- Objective
- Relevant specification
- Relevant modules
- Expected files to change
- Required tests
- Dependencies

If the scope is unclear, inspect the SDD before making assumptions.

---

# 5. Optional Specializations

OpenCode is the primary environment. A single model may perform any task; the specializations below are **optional aids**, not mandatory roles or a required division of work. Use them when they help, and ignore them otherwise.

## Backend specialization

Primary responsibilities: API, backend, database, business logic, authentication, backend tests.

Primary context: `.ai/agents/backend.md`

## Frontend specialization

Primary responsibilities: UI, UX, React, frontend tests.

Primary context: `.ai/agents/frontend.md`

## Infrastructure specialization

Primary responsibilities: Docker, CI/CD, build systems, deployment, Alembic, installer, code signing, infrastructure scripts.

Primary context: `.ai/agents/infra.md`

## Reviewer specialization

Primary responsibilities: review changes, validate specifications, inspect diffs, run relevant tests, detect regressions, detect architectural violations.

The reviewer SHOULD NOT modify implementation code unless explicitly instructed.

Primary context: `.ai/agents/reviewer.md`

## Tester specialization

Primary responsibilities: validation and testing.

Primary context: `.ai/agents/tester.md`

The owner may run all of these tasks with one model, or alternate models sequentially. Free models are preferred for simple tasks; paid models are reserved for difficult or critical work when they add value.

---

# 6. Communication Between Workers

Workers MUST communicate through project artifacts rather than hidden assumptions.

Relevant artifacts include:

- `specs/`
- `tasks.md`
- `.ai/`
- `docs/`
- Git commits
- Git branches
- Pull requests

When a worker discovers an architectural decision that affects another task, it MUST document the decision in the appropriate project artifact.

`docs/` is currently empty (placeholder files). Do not treat those files as sources of truth until they contain content; report the gap instead of inventing documentation.

---

# 7. Worktree Isolation (optional)

Worktree isolation is optional. If worktrees or parallel tools (for example Orca) are used, each worker MUST operate in its own isolated Git worktree and MUST NOT modify another worker's worktree. Without worktrees, the default is sequential work by one model at a time.

---

# 8. Definition of Done

A task is complete only when:

- Implementation matches the relevant specification.
- Required tests pass.
- No unrelated files were modified.
- Changes are reviewable.
- Relevant documentation is updated when required.
- The agent reports what changed and what was validated.

---

# 9. When Context Is Missing

If required information cannot be found:

1. Search the relevant SDD/specification.
2. Search architecture documentation.
3. Inspect the existing implementation.
4. Ask for clarification if the decision materially affects architecture or behavior.

Agents MUST NOT invent requirements.

---

# 10. Context Discipline

The smallest sufficient context is preferred.

Correct:

```text
Global rules
+ Relevant task
+ Relevant specification
+ Relevant architecture
+ Relevant code
```

Incorrect:

```text
Entire repository
+ All specifications
+ All documentation
+ All previous tasks
```

The objective is: minimum context necessary for maximum correctness.
