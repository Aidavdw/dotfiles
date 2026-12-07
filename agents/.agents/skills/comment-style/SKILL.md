---
name: comment-style
description: Audit only the writing style of code comments, and rewrite them as freely as their score allows.
disable-model-invocation: true
argument-hint: "[scope: files, directories, or a git range] (default: changes since this branch forked off its parent)"
---

The mode is `style`, and its rules are `rules.md` in this skill's base directory.

Follow `../audit-comments/SKILL.md`, relative to this skill's base directory:
collect the scope, run this one mode, then finish.
