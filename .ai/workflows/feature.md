\# Feature Workflow — Festival Wachin



This workflow defines how a feature task is implemented from the SDD to validated completion.



\## 1. Identify the task



Start from:



`specs/001-compra-entrada/tasks.md`



Identify:



\- task ID

\- task description

\- dependencies

\- responsible specialist

\- required validation



Never create an implementation task that does not exist in `tasks.md`.



\## 2. Load context



The assigned agent must read:



1\. `.ai/context-protocol.md`

2\. `.ai/agent-rules.md`

3\. relevant agent instructions

4\. assigned task

5\. relevant specification

6\. relevant architecture/data model

7\. directly related implementation



Do not load unrelated documentation.



\## 3. Dependency gate



Before starting implementation:



\- verify all required dependencies are complete

\- verify required contracts exist

\- verify required infrastructure exists

\- verify no blocking task remains



If a dependency is incomplete, BLOCK the task.



Do not work around missing dependencies by inventing architecture.



\## 4. Assignment



The orchestrator assigns the task to the correct specialist.



\### Infrastructure



OpenCode / infrastructure agent.



\### Backend



Claude Code / backend agent.



\### Frontend



Cursor / frontend agent.



\### Review



Reviewer agent.



\### Testing



Tester agent.



\## 5. Implementation



The assigned agent:



1\. reads the required context

2\. implements only the assigned task

3\. follows the SDD

4\. avoids unrelated refactors

5\. works only inside its assigned worktree



\## 6. Self-validation



Before handoff, the implementation agent must:



\- run relevant tests

\- run relevant checks

\- inspect changed files

\- inspect Git diff

\- verify task requirements



Then produce a handoff containing:



\- task ID

\- summary

\- files changed

\- tests executed

\- results

\- blockers

\- known limitations



\## 7. Review gate



The reviewer checks:



\- SDD compliance

\- task requirements

\- architecture

\- changed files

\- Git diff

\- security

\- tests

\- unintended changes



Result must be:



\- PASS

\- FAIL

\- BLOCKED



If FAIL:



Return the task to the responsible implementation agent.



Do not continue dependent tasks.



\## 8. Test gate



The tester executes the required validation.



Result must be:



\- PASS

\- FAIL

\- BLOCKED



If FAIL:



Return the task to the responsible agent.



If BLOCKED:



Identify the environmental or dependency blocker.



\## 9. Completion



A task can only be marked complete when:



\- implementation is complete

\- relevant tests pass

\- review passes

\- no blocking dependency remains

\- the Git diff contains only expected changes



\## 10. Parallel execution



Parallel execution is allowed only when:



\- tasks have no unresolved dependency

\- agents work in isolated worktrees

\- tasks do not conflict on the same critical files

\- the SDD permits independent development



When in doubt, execute sequentially.



\## 11. Integration



After required tasks are complete:



1\. integrate the work

2\. inspect the combined diff

3\. run integration tests

4\. run relevant regression tests

5\. verify SDD compliance



Do not declare the feature complete before final validation.



\## 12. Final report



Report:



\- completed tasks

\- reviewed tasks

\- tested tasks

\- failed tasks

\- blocked tasks

\- remaining dependencies

\- integration status



A feature is complete only when all required tasks and validation gates have passed.

