# AI AGENT RULES

## 1. Source of truth

The project specifications are the source of truth.

Before modifying code, the agent MUST inspect the relevant specifications and architectural documents.

Never contradict an existing SDD decision without explicitly identifying the conflict.

## 2. Scope

Only modify files necessary for the assigned task.

Do not perform unrelated refactors.

Do not rewrite working architecture without explicit authorization.

## 3. Tasks

Every implementation must correspond to a task from `tasks.md`.

Before starting:

* identify the assigned task
* inspect its dependencies
* inspect the relevant specifications

After implementation:

* verify the task requirements
* run the required tests/checks
* report the result

## 4. Git

Work only inside the assigned git worktree.

Never modify another agent's worktree.

Never reset, delete, or overwrite another agent's branch.

## 5. Validation

Never consider a task complete merely because the code was written.

The agent must:

1. implement
2. test
3. inspect the diff
4. fix discovered problems
5. report completion

## 6. Communication

When blocked:

* explain the blocker
* identify the affected task
* do not invent an architectural decision

When a specification appears incorrect:

* report the conflict
* do not silently rewrite the specification

## 7. Context efficiency

Do not load every project document into context.

Read only:

* global rules
* relevant architecture
* relevant specification
* assigned task
* directly related code

Avoid repeating information already available in repository files.
