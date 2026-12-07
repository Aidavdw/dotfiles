---
name: review-single
description: "Review code for one thing only (e.g. performance, helpers) through one read-only reviewer subagent, and render its report."
disable-model-invocation: true
argument-hint: "<reviewer> <scope> [authority: docs and sections] [context]"
---

Run one reviewer on a scope. You only brief it and render its report; the reviewing is its job.
Paths below are relative to this skill's base directory.

1. **Pick the reviewer.** It is a file in `references/`, named without `.md`.
   If the user names none, or one that is not there, list the files and ask.

2. **Brief it.** Make a directory with `mktemp -d`, and spawn one fresh subagent in the background
   (Claude Code: a `general-purpose` agent; pi: `acp_delegate`), and wait for it.
   Its prompt is only this, with absolute paths:

   ```text
   Instructions: <reviewer.md>
   Rules: <references/<reviewer>.md>
   Checkout: <root of the repository>
   Scope: <the scope the user named>
   Report: <the temp directory>/<reviewer>.json
   Authority: <doc> — "<section>", "<section>"   (one line per doc the user named; else "none")
   Context: <what else the user said; else "none">
   ```

3. **Render** with `python3 scripts/report.py render <report>`, and show the output to the user as it is, in a code block.
   If the report does not validate, tell the reviewer the errors and have it fix the report.
