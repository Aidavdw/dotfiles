---
name: rules-pass-comments
description: Check Rust and Python code comments against every comment ruleset, and write the fixes back.
disable-model-invocation: true
argument-hint: "[scope: files, directories, or a git range] (default: changes since this branch forked off its parent)"
---

Follow `../rules-pass-single/SKILL.md`, relative to this skill's base directory,
with text `comments` and these rulesets, in this order: `comment-necessity`, `comment-duplication`, `comment-style`.
`comment-style` also applies `write-like-human`, so that needs no ruleset of its own.
