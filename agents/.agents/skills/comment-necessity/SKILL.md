---
name: comment-necessity
description: Audit only whether code comments should exist and are true (gate, budget, wrong claims, renames).
disable-model-invocation: true
argument-hint: "[scope: files, directories, or a git range] (default: changes since this branch forked off its parent)"
---

The mode is `necessity`, and its rules are `rules.md` in this skill's base directory.

Follow `../audit-comments/SKILL.md`, relative to this skill's base directory:
collect the scope, run this one mode, then finish.
