---
name: rules-pass-comments
description: Check Rust and Python code comments against every comment ruleset in turn, and write the fixes back.
disable-model-invocation: true
argument-hint: "[scope: files, directories, or a git range] (default: changes since this branch forked off its parent)"
---

Follow `../rules-pass-single/SKILL.md`, relative to this skill's base directory, with these changes:

1. **Collect** once, with text `comments`.
2. **Run** the rulesets in turns on that one state file, in this order:
   `comment-necessity`, `comment-duplication`, `comment-style`.
   `comment-style` also applies `write-like-human`, so that needs no pass of its own.
3. **Finish** once, after the last round, passing all three rulesets to `write_back.py`.
