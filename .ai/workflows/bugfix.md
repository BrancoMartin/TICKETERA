\# Bugfix Workflow — Festival Wachin



This workflow defines how bugs are investigated, fixed, reviewed, and validated.



\## 1. Identify the problem



Before modifying code, identify:



\- reported behavior

\- expected behavior

\- affected component

\- related task or requirement

\- reproduction steps



Do not assume the expected behavior.



Use the SDD and existing implementation as the source of truth.



\## 2. Load context



Read only the required context:



1\. `.ai/context-protocol.md`

2\. `.ai/agent-rules.md`

3\. relevant agent instructions

4\. relevant specification

5\. relevant architecture/data model

6\. affected implementation

7\. relevant tests



Do not inspect the entire repository unnecessarily.



\## 3. Reproduce



Before fixing the bug:



\- reproduce the failure when possible

\- identify the failing layer

\- identify the smallest relevant scope

\- inspect existing tests



If the problem cannot be reproduced, report the limitation.



Do not invent a root cause.



\## 4. Assign the fix



The orchestrator assigns the bug to the appropriate specialist.



\### Backend



Claude Code / backend agent.



\### Frontend



Cursor / frontend agent.



\### Infrastructure



OpenCode / infrastructure agent.



If the bug crosses multiple components, coordinate the specialists instead of allowing one agent to modify unrelated areas.



\## 5. Implement the fix



The assigned agent must:



\- make the smallest appropriate change

\- preserve existing architecture

\- follow the SDD

\- avoid unrelated refactors

\- add or update tests when appropriate

\- work inside its assigned worktree



Do not change requirements to make the bug disappear.



\## 6. Regression protection



Every bugfix should include appropriate regression validation.



When practical:



\- reproduce the original failure with a test

\- implement the fix

\- verify the test now passes

\- run related existing tests



Critical business logic must receive explicit regression coverage.



\## 7. Self-validation



Before handoff:



1\. run relevant tests

2\. inspect changed files

3\. inspect Git diff

4\. verify no unrelated changes

5\. verify the original problem is resolved



Handoff must include:



\- bug description

\- root cause

\- task/requirement affected

\- files changed

\- tests executed

\- results

\- remaining limitations



\## 8. Review gate



Reviewer verifies:



\- root cause is correctly addressed

\- fix follows the SDD

\- architecture remains intact

\- scope is appropriate

\- regression protection exists

\- no unrelated changes were introduced



Result:



\- PASS

\- FAIL

\- BLOCKED



If FAIL, return the fix to the responsible specialist.



\## 9. Test gate



Tester validates:



\- original failure

\- regression test

\- related functionality

\- relevant integration behavior



Result:



\- PASS

\- FAIL

\- BLOCKED



Do not report PASS when the original failure was not validated.



\## 10. Completion



A bugfix is complete only when:



\- the cause has been addressed

\- the original behavior is fixed

\- regression validation passes

\- review passes

\- no blocking issue remains



\## 11. SDD conflicts



If fixing the bug requires changing an SDD decision:



STOP.



Report:



\- affected requirement

\- current implementation

\- conflict

\- proposed change



Do not silently modify the specification.



\## 12. Final report



Report:



\- bug

\- root cause

\- fix

\- files changed

\- tests executed

\- review result

\- remaining issues

\- integration status

