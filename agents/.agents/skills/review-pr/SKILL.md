---
name: review-pr
description: "Review a PR for an approve verdict: explain it, flag what needs attention, then have read-only reviewer subagents hunt bugs (with reproducers), weak tests, architectural problems and unclear comments, and merge their reports into one."
disable-model-invocation: true
argument-hint: "[scope: a crate, directory or file, or all the changes since a certain commit] (default: all changes since this branch forked off its parent branch)"
---

Review the PR in the checkout and decide whether the user should approve it.
The **verdict** is the product: every finding either changes it or explains it.
Report what would change the verdict or what a future reader of the code would get wrong;
that bar leaves out style, cosmetics, micro-performance and the user's personal conventions
(helpers after callers, `PlSmallStr` via `.into()`, the doc-comment wording of the `comments` skill),
which apply only to the user's own code.
Paths below are relative to this skill's base directory.

## Guardrails

The checkout belongs to the user. Leave `HEAD`, the branch and the index exactly as they are:
no `add`, `commit`, `reset`, `switch` or `stash`.
The only files you write in the repo are fixes and reproducers the user asks to keep, always unstaged.
Everything else (reports, reproducers, pictures) lives in one temp directory from `mktemp -d`,
so the user has nothing to clean up when they dismiss a finding.

## Steps

1. **Find the diff and the scope.**
   - **The scope** is what the user names: a crate (`pc-engine` means `compute-plane/crates/pc-engine`),
     a directory, a file or a commit to diff from. Ask when it is ambiguous.
     Review every change in scope, staged or not.
   - **Default**, if the user names nothing: `git diff <fork point>`,
     from `python3 ../rules-pass-single/scripts/fork_point.py` (it prints `<sha> <branch>`). Say which branch it picked.
     If it warns that the branch is not the default branch, ask the user which of the two fork points to use.

   Done when you have the diff command and the list of files in scope.

2. **Explain the changes in the code.** Read the scoped diff in full, and the code around it that it calls or implements.
   Write what the PR does and why: the problem it solves, the mechanism, then the changes file by file.
   Give the whole PR a sentence or two and the scope the detail. Use the code's own terms.

3. **List what deserves attention.** Each place as `file:line` with one line on why:
   - **Critical**: code that decides query results (lowerings, pre/post-agg splits, partitioning and order properties, the order tag),
     the cost model (it shifts plan choice for every query), traits and helpers that many nodes share,
     wire types in `contracts/` and serialization, defaults and dev opts.
   - **Unusual**: a special case for one expression shape, `unsafe`, an `unwrap` on a reachable path,
     changed expected values in tests, deleted or skipped tests, a new dependency, global state,
     a pc-engine workaround for what is a polars OSS bug.

   Also pick the **pictures**: each new lowering, and each data flow that is hard to follow in prose
   (what a node becomes through the passes, how a value travels between stages, how two rewrites interact).
   One picture per subject; none when the PR has no such subject.

   Done when every hunk in scope is explained in step 2, listed here, or plainly routine.

4. **Pick where reproducers run.** Pick the spot in the test suite a reproducer would run from
   (an integration test directory, a test module next to the existing ones),
   so that it can use the suite's fixtures and helpers.

5. **Send the reviewers.** Spawn them in one message, in the background, each a fresh subagent
   (Claude Code: a `general-purpose` agent; pi: `acp_delegate`):
   `correctness`, `tests`, `architecture` and `comments`, one subagent each;
   or, when the scoped diff is under about 150 lines, two subagents: `correctness` with `tests`, and `architecture` with `comments`.
   Each prompt is the brief in `../review-single/brief.md`, all with the same temp directory, with
   - `Scope`: the diff command and the list of files in scope;
   - `Authority`: none;
   - `Context`: the **Context** below for every reviewer and for that reviewer, and the explanation and attention list from steps 2–3.

   Then post steps 2–3 and the pictures to the user, who reads them while the subagents run. Wait for all of them.
   If a report does not validate (`python3 ../review-single/scripts/report.py validate <report>`),
   tell that reviewer the errors and have it fix the report.

6. **Verify every finding** yourself, in sequence: parallel builds and compute planes collide.
   - **Bugs need a reproducer that goes red** on the PR's code.
     To run one, copy it from the temp directory to the spot from step 4, run it,
     and delete the copy straight after, also when the run fails; edits go to the file in the temp directory.
     Add the run (command and the output that matters) to the finding's `evidence`.
   - If a reproducer that passes refutes its finding, drop the finding.
     Keep an unreproduced finding only when the code leaves no doubt, and start its `claim` with "Unreproduced:".
   - **Introduced or pre-existing**: check whether the faulty code is in the diff.
     A bug the PR moves or exposes is still reported; start its `claim` with "Pre-existing:".
   - Drop findings that fail the verdict bar above.

   Done when every surviving finding has a red reproducer or a stated reason it has none.

7. **Merge** the reports into `<temp directory>/merged.json`, in the same format
   (`../review-single/report.schema.json`), starting with:
   - `orchestrator`: `review-pr`.
   - `time`: now, from `date -Iseconds`.
   - `reviewer`: the list of every reviewer.
   - `facts`: first `"Verdict"`: *approve*, *approve with comments* or *request changes*, and one sentence why;
     then `"Diff"`: the diff command; then the facts of every report (`"Architecture"` and `"Comments"` among them).
   - `rules`: empty. A rule that fails is already a finding.
   - `findings`: the ones that survived step 6. Give findings about the same part of the code the same `item` and `file`,
     as the report groups by them. Drop duplicates, and merge findings that two reviewers reached from different sides into one,
     with the higher severity, the evidence items of both, and one `summary` that covers both.
     Keep findings that contradict each other as they are: give both an `id`, and list the other's `id` in `contradicts`.
   - `searched` and `not_checked`: those of every report, plus what you did not check (tests not run, files outside the scope).

   Then run `python3 ../review-single/scripts/report.py validate` on it, and fix it until it passes.

8. **Report.** Run `python3 ../review-single/scripts/report.py render <merged.json> > <temp directory>/merged.md`.
   Tell the user the verdict and its sentence, and the path of the Markdown; do not show the rest of the report in the chat.
   If you have the `open-in-zathura` tool, open it with that too; else tell the user to open the file.
   Then put the findings on a todo list, one task per finding:
   - With pi's `todo` tool (from rpiv-todo): call it with the JSON that `python3 ../review-single/scripts/report.py todo <merged.json>` prints.
   - Else, if you have another todo or task-list tool, create one task per line of `python3 ../review-single/scripts/report.py checklist <merged.json>`.
   - Else paste that checklist into the chat.
   The findings have ids, so the user can pick them ("fix f1a and f2b").

9. **Fix what the user picks.** Add a reproducer to the repo only when the user asks for it,
   as a regular test in the style of its neighbours.
   After each finding you finish, mark its task done, and give a one-line commit message for the fix in a code block, with no body.
   Then end your reply with the findings still open: one line each, with its id, severity and a few words on what goes wrong.
   The ids stay fixed for the rest of the conversation; say so when none are left.

## Context

- Every reviewer:
  - "The question is approval. Report what would make the user withhold approval or ask for a change,
    and what a future reader of the code would get wrong.
    Style, cosmetics, micro-performance and personal conventions (helpers after callers, `PlSmallStr` via `.into()`,
    doc-comment mood) are out of scope; so is the *consider* severity."
  - "Read past just the diff: callers, the traits a change implements, the neighbouring code that does the same thing."
  - "Do not build or run anything: the reviewers run side by side, and parallel builds and compute planes collide."
- `correctness` and `tests`: the edges "the order tag on and off (dev opt `allow_order_tag`), `k = 0`, empty partitions and groups, list dtypes".
- `correctness`: the spot from step 4 that reproducers run from.
- `architecture`: "Generic structures (`StageGraph`) stay generic."
