---
name: review-bulk
description: "Review code with several read-only reviewer subagents, chosen and briefed by an orchestrator (e.g. geopolars-kernel), and merge their reports into one."
disable-model-invocation: true
argument-hint: "<orchestrator> <scope>"
---

Send out the reviewers an orchestrator picks, and merge what they report.
The orchestrators are the files in `orchestrators/` in this skill's base directory, named without `.md`.
If the user names none, or one that is not there, list them and ask.

You do no reviewing yourself: you gather what the reviewers need, send them, and merge.
Never check a finding against the code, so that your context stays small.

## Steps

1. **Gather.** Follow the orchestrator's steps.
   They give you the checkout, the scope, the reviewers to send, and each reviewer's `Authority` and `Context`.
   When the user names several orchestrators, follow each, and send all their reviewers together.

2. **Send the reviewers.** Make a directory with `mktemp -d`.
   Spawn every reviewer in one message, in the background, as a fresh subagent
   (Claude Code: a `general-purpose` agent; pi: `acp_delegate`).
   The reviewer files live in `../review-single/`, relative to this skill's base directory.
   Each prompt is only this, with absolute paths:

   ```text
   Instructions: <../review-single/reviewer.md>
   Rules: <../review-single/references/<reviewer>.md>
   Checkout: <root of the repository>
   Scope: <the scope>
   Report: <the temp directory>/<reviewer>.json
   Authority: <doc> — "<section>", "<section>"   (one line per doc; else "none")
   Context: <from the orchestrator; else "none">
   ```

   Wait for all of them.
   If a report does not validate (`python3 ../review-single/scripts/report.py validate <report>`),
   tell that reviewer the errors and have it fix the report.

3. **Merge** the reports into `<temp directory>/merged.json`, in the same format
   (`../review-single/report.schema.json`):
   - `reviewer`: the list of every reviewer.
   - `facts`: the facts of every report, plus any the orchestrator adds.
   - `rules`: empty. A rule that fails is already a finding.
   - `findings`: give findings about the same part of the code the same `item` and `file`, as the report groups by them.
     Drop duplicates, and merge findings that two reviewers reached from different sides into one,
     with the higher severity and the evidence of both.
     Keep findings that contradict each other as they are: give both an `id`,
     and list the other's `id` in `contradicts`.
   - `searched` and `not_checked`: those of every report.

   Then run `python3 ../review-single/scripts/report.py validate` on it, and fix it until it passes.

4. **Report.** Run `python3 ../review-single/scripts/report.py render <merged.json>`,
   and show the output to the user as it is, in a code block.
   The findings have ids, so the user can pick them ("fix f1a and f2b").
