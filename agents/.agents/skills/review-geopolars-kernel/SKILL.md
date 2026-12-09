---
name: review-geopolars-kernel
description: "Review one kernel of geopolars-compute with several read-only reviewer subagents, and merge their reports into one."
disable-model-invocation: true
argument-hint: "<module in geopolars-compute/src, or an expression>"
---

You gather what the reviewers need, send them, and merge their reports; the reviewing is theirs.
Take each finding as reported, without reading the code behind it, so that your context stays small for the merge.

The scope the user names is a module in `geopolars-compute/src`, or an expression.

## Steps

1. **Find the checkout.** It is the root of the repository you are in.
   The user has several checkouts, so never assume a fixed path.
   Start `make test` there in the background now. The reviewers run code, so they wait for it.

2. **Find the kernel.** For an expression, find the kernel module(s) it calls.
   Ask when it is ambiguous.
   Done when you have the path of every kernel module in scope: that is the `Scope` of every reviewer.

3. **Classify each kernel by its path**, without reading it:
   - **Native**: in `geopolars-compute/src/native`.
   - **GEOS**: in `geopolars-compute/src/geos`.
   - **PROJ**: `proj.rs`.

   Leave `rsgeo` alone: it is not in use, and not reviewed.
   An expression with both a native and a GEOS kernel gets the reviewers and authority of both kinds.
   Add the fact `"Kind": "<kind> (<path>)"` to the merged report, one per kernel.

4. **Wait for the build.** If `make test` fails, stop: tell the user why, and send no reviewers.

5. **Pick the reviewers**: every reviewer in the Authority table below,
   except `geopolars-geos` unless a GEOS kernel is in scope.
   Brief each with its `Authority` and `Context` below,
   and put the `Kind` of every kernel in scope from step 3 in every reviewer's `Context`.

6. **Send the reviewers.** Spawn every reviewer in one message, in the background, as a fresh subagent
   (Claude Code: a `general-purpose` agent; pi: `acp_delegate`).
   Each prompt is the brief in `../review-single/brief.md` (relative to this skill's base directory),
   all with the same temp directory.
   Wait for all of them.
   If a report does not validate (`python3 ../review-single/scripts/report.py validate <report>`),
   tell that reviewer the errors and have it fix the report.

7. **Merge** the reports into `<temp directory>/merged.json`, in the same format
   (`../review-single/report.schema.json`), starting with:
   - `orchestrator`: `review-geopolars-kernel`.
   - `time`: now, from `date -Iseconds`.
   - `reviewer`: the list of every reviewer.
   - `facts`: the facts of every report, plus the `Kind` facts from step 3.
   - `rules`: empty. A rule that fails is already a finding.
   - `findings`: give findings about the same part of the code the same `item` and `file`, as the report groups by them.
     Drop duplicates, and merge findings that two reviewers reached from different sides into one,
     with the higher severity, the evidence items of both, and one `summary` that covers both.
     Keep findings that contradict each other as they are: give both an `id`,
     and list the other's `id` in `contradicts`.
   - `searched` and `not_checked`: those of every report.

   Then run `python3 ../review-single/scripts/report.py validate` on it, and fix it until it passes.

8. **Report.** Run `python3 ../review-single/scripts/report.py render <merged.json> > <temp directory>/merged.md`.
   Do not show the report in the chat: give the user the path of the Markdown only.
   If you have the `open-in-zathura` tool, open it with that too; else tell the user to open the file.
   Then put the findings on a todo list, one task per finding:
   - With pi's `todo` tool (from rpiv-todo): call it with the JSON that `python3 ../review-single/scripts/report.py todo <merged.json>` prints.
   - Else, if you have another todo or task-list tool, create one task per line of `python3 ../review-single/scripts/report.py checklist <merged.json>`.
   - Else paste that checklist into the chat.
   The findings have ids, so the user can pick them ("fix f1a and f2b").

## Authority

The guides are in `docs/source/geo/development/`:
`kernel-implementation-guide.md` (*general*), `native-kernel-implementation-guide.md` (*native*),
and `geos-kernel-implementation-guide.md` (*GEOS*).
Give a reviewer the sections of the native or GEOS guide only for kernels of that kind.
PROJ kernels get the native guide's sections.

Every reviewer gets the general guide's "The target, and legacy names" first, with this `Context`:
"The code may still use the legacy names. They are not findings in themselves, except for `geopolars-api-args`."

| Reviewer | Authority |
|---|---|
| `geopolars-kernel-pattern` | general: "The entry point" (with "Work on the arrays, not on single items"), "Dispatch" (with "Const or runtime branching"), "Trimmed and untrimmed views", "Backends". native: "Shapes", "Points and nested kinds". GEOS: "Shapes", "One container for GEOS geometries". |
| `helpers` | general: "Helpers". |
| `performance` | general: "Passes and allocation". native: "Vectorising simple kernels". |
| `geopolars-api-args` | `geopolars/docs/source/reference/common_arguments.rst`, all of it. |
| `geopolars-missing-values` | general: "Valid input" (with "NaN, infinity and empties"), "Nulls", "Errors", "MaskedParts". native: "`early_coord_check`". GEOS: "Trivial rows never reach GEOS", "Coordinate checks and GEOS errors". Also `geopolars/docs/source/reference/common_arguments.rst`, `docs/source/geo/concepts/validity.md` and `docs/source/geo/development/tier-per-expression.md`, all of them. |
| `geopolars-geos` | GEOS: "Orientation of new rings". |

## Context

- `helpers`:
  - Search `geopolars-compute` and `geopolars-views`.
  - Shared helpers go in `geopolars-compute/src/utils`.
  - Known shared helpers: `per_row.rs`, `row_or_null` in `error.rs`, `native/coordinate_selection.rs`, and `GeosRow` in `geos/mod.rs`.
  - The siblings are the kernel modules.
    An import of another kernel's main thing, as "Helpers" in the general guide defines it, is fine: do not report it.
    Calling another kernel as a whole (e.g. `add_parts` using the `is_empty` kernels) is fine too,
    unless it pays for a whole pass to get a small piece of it.
- `performance`: whether a computation is harmless under a null is for `geopolars-missing-values`.
