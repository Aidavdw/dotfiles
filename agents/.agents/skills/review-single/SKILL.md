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

2. **Build.** The reviewer runs the code, so it needs a build.
   In the root of the repository, run the build and tests the repository documents (its Makefile, README or contributing guide).
   If they fail, stop: tell the user why, and send no reviewer.

3. **Brief it.** Spawn one fresh subagent in the background
   (Claude Code: a `general-purpose` agent; pi: `acp_delegate`), and wait for it.
   Its prompt is the brief in `brief.md`: the `Scope`, `Authority` and `Context` are what the user named.

4. **Render** with `python3 scripts/report.py render <report> > <report>.md`.
   Do not show the report in the chat: give the user the path of the Markdown only.
   If you have the `open-in-zathura` tool, open it with that too; else tell the user to open the file.
   Then put the findings on a todo list, one task per finding:
   - With pi's `todo` tool (from rpiv-todo): call it with the JSON that `python3 scripts/report.py todo <report>` prints.
   - Else, if you have another todo or task-list tool, create one task per line of `python3 scripts/report.py checklist <report>`.
   - Else paste that checklist into the chat.
   If the report does not validate, tell the reviewer the errors and have it fix the report.
