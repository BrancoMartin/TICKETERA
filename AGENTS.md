# Plataforma de Ticketing Multi-Evento — OpenCode

This repository is the **multi-evento copy**. The original Festival Wachín project and its database stay intact and separate; nothing here imports or overwrites them.

Before modifying code, you MUST read:

`.ai/context-protocol.md`

Then read:

`.ai/agent-rules.md`

Follow the context loading protocol strictly.

## Governance sources

- `.specify/memory/constitution.md` is the project constitution (**v1.1.0**, ratified 2026-09-04, amended 2026-10-29) and the highest-authority document. Amendment B-01 is applied in this copy only.
- `.ai/agent-rules.md` defines agent operating rules and is subordinate to the constitution.
- `specs/002-multi-evento/` is the current SDD. Its documentation is updated; open observations and the latest independent ratification are recorded in `audit/`. The project is **not approved for implementation or production**: code defects and pending decisions remain. The blocking gates are defined only in `specs/002-multi-evento/decisions.md` §5.
- `specs/001-compra-entrada/` is the preserved historical specification of the original project. Read-only.
- Do not invent, recreate, or claim to have recovered governance documents. Verify their paths in the repository before referencing them.

## Working model (OpenCode)

- OpenCode is the main development and management environment. The owner selects and alternates free and paid models.
- Work is primarily sequential: one model performs a bounded task, results are verified, then the owner may choose another model.
- Agents, subagents, or parallel execution are **optional** when useful and supported. There is no mandatory split of backend, frontend, and infrastructure across different tools or agents.
- Free models are preferred for simple tasks; paid models are reserved for difficult or critical work when they add value.
- Critical changes require relevant automated tests and, when possible and useful, an additional review by another model.
- Agents may recommend decisions but never approve them on the owner's behalf.
- Ask for approval before destructive changes, important decisions, or deployments.

## Rules

- Follow the SDD as the source of truth; do not invent requirements.
- Read only context relevant to the current task; do not inspect the entire repository unnecessarily.
- Do not modify unrelated files. Do not modify the original project or `specs/001-compra-entrada/`.
- Never commit real secrets, `.env` files, or production data.
- Do not run migrations, seeds, deployments, or destructive commands without explicit approval.
- Run relevant validation before declaring a task complete.

## Definition of done

A task is complete only when:

- it satisfies its acceptance criteria;
- the relevant tests/checks pass;
- critical changes were reviewed when possible;
- no unrelated files were modified;
- the agent reports what changed and what was validated.
