---
name: rules-pass-bulk
description: Check text against several rulesets in turn, as an orchestrator (e.g. comments) lays out, and write the fixes back.
disable-model-invocation: true
argument-hint: "<orchestrator> [scope: files, directories, or a git range] (default: changes since this branch forked off its parent)"
---

The orchestrators are the files in `orchestrators/` in this skill's base directory, named without `.md`.
If the user names none, or one that is not there, list them and ask.

An orchestrator names the text to collect, and the rulesets to run in order.
Follow `../rules-pass-single/SKILL.md`, relative to this skill's base directory, with these changes:

1. **Collect** once, with the orchestrator's text.
2. **Run** each ruleset in the orchestrator's order on that one state file,
   without going back to an earlier one.
3. **Finish** once, after the last ruleset, plus any steps the orchestrator adds.
