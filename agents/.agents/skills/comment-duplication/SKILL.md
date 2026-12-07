---
name: comment-duplication
description: Audit only code comments that repeat what is written elsewhere or what every reader knows, and replace or move it.
disable-model-invocation: true
argument-hint: "[scope: files, directories, or a git range] (default: changes since this branch forked off its parent)"
---

The mode is `duplication`, and its rules are `rules.md` in this skill's base directory.

Follow `../audit-comments/SKILL.md`, relative to this skill's base directory:
collect the scope, run this one mode, then finish.
