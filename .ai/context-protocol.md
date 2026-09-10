\# Festival Wachin — Context Protocol



\## Purpose



This file defines how AI agents must load project context.



The goal is to minimize token usage while preserving correctness.



Agents MUST NOT read the entire repository, all specifications, or all documentation by default.



\---



\# 1. Source of Truth Hierarchy



When information conflicts, use this priority order:



1\. `.ai/agent-rules.md`

2\. Relevant specification in `specs/`

3\. Relevant project architecture documentation

4\. Relevant task in `tasks.md`

5\. Existing implementation

6\. Other documentation

7\. Agent assumptions



Agents MUST NOT override a specification based on assumptions.



\---



\# 2. Context Loading Protocol



Before modifying code, the agent MUST:



\### Step 1 — Read global rules



Read:



```text

.ai/agent-rules.md

Step 2 — Identify the task



Read only the task currently being executed.



If the task comes from tasks.md, locate the specific task instead of reading unrelated tasks.



Step 3 — Identify relevant specification



Read only the specification directly related to the task.



Do NOT load every file inside:



specs/

Step 4 — Identify relevant architecture



Read:



.ai/architecture.md



only when the task involves architectural decisions, cross-module changes, database structure, APIs, infrastructure, or system boundaries.



Step 5 — Inspect relevant code



Search for the implementation related to the task.



Agents MUST prefer targeted search over reading large directories.



Step 6 — Implement



Modify only the files necessary to complete the task.



Step 7 — Validate



Run the tests, checks, linters, or build commands relevant to the modified area.



3\\. Token Efficiency Rules



Agents MUST:



Read only relevant files.

Search before reading large files.

Avoid reading entire directories.

Avoid rereading unchanged files.

Reuse previously established context.

Prefer targeted file ranges when possible.

Avoid loading unrelated specifications.

Avoid repeating the entire project context in prompts.



Agents MUST NOT:



Read the entire repository before starting.

Read every specification automatically.

Read every documentation file automatically.

Dump large files into context unnecessarily.

Reconstruct architecture from scratch when .ai/architecture.md already contains it.

4\\. Task Scope



Every task MUST have a defined scope.



Before editing, identify:



Objective

Relevant specification

Relevant modules

Expected files to change

Required tests

Dependencies



If the scope is unclear, inspect the SDD before making assumptions.



5\\. Agent Specialization

Backend Agent



Primary responsibilities:



API

Backend

Database

Business logic

Authentication

Backend tests



Primary context:



.ai/agents/backend.md

Frontend Agent



Primary responsibilities:



UI

UX

React

Electron frontend

Styling

Frontend tests



Primary context:



.ai/agents/frontend.md

Infrastructure Agent



Primary responsibilities:



Docker

CI/CD

Build systems

Deployment

Alembic

Installer

Code signing

Infrastructure scripts



Primary context:



.ai/agents/infra.md

Reviewer Agent



Primary responsibilities:



Review changes

Validate specifications

Inspect diffs

Run relevant tests

Detect regressions

Detect architectural violations



The reviewer SHOULD NOT modify implementation code unless explicitly instructed.



Primary context:



.ai/agents/reviewer.md

6\\. Cross-Agent Communication



Agents MUST communicate through project artifacts rather than hidden assumptions.



Relevant artifacts include:



specs/

tasks.md

.ai/

docs/

Git commits

Git branches

Pull requests



When an agent discovers an architectural decision that affects another agent, it MUST document the decision in the appropriate project artifact.



7\\. Worktree Isolation



Agents working through Orca MUST operate in isolated Git worktrees.



An agent MUST NOT modify another agent's worktree.



Agents should assume that other agents may be working in parallel.



8\\. Definition of Done



A task is complete only when:



Implementation matches the relevant specification.

Required tests pass.

No unrelated files were modified.

Changes are reviewable.

Relevant documentation is updated when required.

The agent reports what changed and what was validated.

9\\. When Context Is Missing



If required information cannot be found:



Search the relevant SDD/specification.

Search architecture documentation.

Inspect the existing implementation.

Ask for clarification if the decision materially affects architecture or behavior.



Agents MUST NOT invent requirements.



10\\. Context Discipline



The smallest sufficient context is preferred.



Correct:



Global rules

\\+

Relevant task

\\+

Relevant specification

\\+

Relevant architecture

\\+

Relevant code



Incorrect:



Entire repository

\\+

All specifications

\\+

All documentation

\\+

All previous tasks



The objective is:



Minimum context necessary for maximum correctness.





Guardalo y cerrá el Notepad.



\\---



\\### Paso 3 — verificar



Volvé al CMD y ejecutá:



```cmd

type .ai\\\\context-protocol.md



