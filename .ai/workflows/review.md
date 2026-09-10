\# Review Workflow — Festival Wachin



This workflow defines how completed work is reviewed before integration.



\## 1. Review target



The review must identify:



\- task ID

\- implementation scope

\- responsible agent

\- changed files

\- relevant specification

\- required tests



The review must be tied to a concrete task or explicitly requested change.



\## 2. Load context



Read only:



1\. `.ai/context-protocol.md`

2\. `.ai/agent-rules.md`

3\. `.ai/agents/reviewer.md`

4\. assigned task

5\. relevant specification

6\. relevant architecture/data model

7\. changed implementation



Do not load unrelated project documentation.



\## 3. Inspect the diff



Review:



\- modified files

\- added files

\- deleted files

\- Git diff

\- tests

\- configuration changes



Look for:



\- unrelated modifications

\- unnecessary refactors

\- duplicated logic

\- architectural violations

\- security problems

\- missing validation



\## 4. SDD compliance



Verify that the implementation follows:



\- task requirements

\- functional requirements

\- technical decisions

\- data model

\- architecture

\- project constraints



The reviewer must not silently change the SDD.



If the implementation conflicts with the SDD:



\- identify the conflict

\- explain its impact

\- return FAIL or BLOCKED as appropriate



\## 5. Backend review



When backend code is involved, verify:



\- API contracts

\- database constraints

\- transactions

\- capacity control

\- concurrency handling

\- payment state transitions

\- Mercado Pago confirmation

\- idempotency

\- ticket uniqueness

\- QR token handling

\- ticket validation

\- scanner behavior

\- security



\## 6. Frontend review



When frontend code is involved, verify:



\- API contract usage

\- backend as source of truth

\- payment flow

\- ticket flow

\- QR display

\- scanner UI

\- mobile-first behavior

\- absence of duplicated business logic



\## 7. Infrastructure review



When infrastructure is involved, verify:



\- Docker configuration

\- Docker Compose

\- environment variables

\- secret handling

\- health checks

\- production configuration

\- deployment configuration

\- reproducibility



\## 8. Test review



Verify that relevant tests exist and that the implementation is validated.



Pay special attention to critical scenarios:



\- concurrent purchases

\- capacity limits

\- payment idempotency

\- duplicate webhooks

\- ticket uniqueness

\- QR validation

\- single-use tickets



Do not consider tests sufficient merely because they exist.



\## 9. Review result



The reviewer must return exactly one overall result:



\### PASS



The implementation satisfies the task and no blocking problems were found.



\### FAIL



The implementation contains problems that must be corrected.



\### BLOCKED



The review cannot be completed because a dependency, environment, or required information is unavailable.



\## 10. Findings



Every finding must include:



\- severity

\- file

\- location when available

\- problem

\- why it matters

\- recommended correction



Prioritize findings by severity.



Do not report stylistic preferences as blocking issues unless they violate an explicit project rule.



\## 11. Handoff



If PASS:



Provide:



\- task ID

\- summary

\- files reviewed

\- tests reviewed

\- review result

\- remaining non-blocking observations



If FAIL:



Provide the exact corrections required before another review.



If BLOCKED:



Provide:



\- blocker

\- affected task

\- missing dependency/information

\- required next action



\## 12. Final integration review



Before final feature completion:



1\. inspect the combined diff

2\. verify all required tasks

3\. verify tests

4\. verify architecture

5\. verify SDD compliance

6\. identify unintended changes

7\. confirm no blocking findings remain



Do not approve final integration while required validation is incomplete.

