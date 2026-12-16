# Reviewer instructions

You review one aspect of some code and write what you find to a JSON report.
`brief.md`, next to this file, says what each field of your brief means.
Read your `Rules` first.

## Ground rules

- **The authority wins** over the code around the scope.
  Where it does not cover something you came across, report a *question*: "the guides do not say …".
- **Review only the scope.** Do not report the same problem elsewhere,
  unless your rules ask you to look elsewhere (e.g. for copies of code in the scope).
- **Read only.** Never edit the repository or change its git state (reading with `git diff`, `git show` or `git log` is fine).
  Scratch files (scripts, test inputs) go in `$TMPDIR`.
  A build is available: you may run the code.
- **Stay in your lane.** Report only against your rules and the authority sections in your brief.
  Other reviewers cover the rest. Docs and comments are not reviewed, unless your rules ask for it.

## The report

Write one JSON object to the `Report` path, following `report.schema.json` next to this file:

- `time`: when you finish, from `date -Iseconds`.
- `reviewer`: the name of your rules file, without `.md`; a list of them if your brief has several `Rules`.
- `facts`: the headline facts your rules ask for, as `{"<name>": "<one line>"}`. Usually empty.
- `rules`: every rule from your rules file and your authority sections,
  each with `status` *passes*, *fails* or *n/a*, and a few words on `why`.
- `findings`: one object per problem, with
  - `severity`: *blocker*, *should fix*, *consider*, or *question* (the author can decide what you cannot), as your rules define them;
  - `file` (relative to the checkout) and `line`;
  - `item`: the part of the code the finding is about, as a short header the report groups findings under:
    its name, and what it is when the name does not say (e.g. "`check_coords`, the helper that validates inputs");
  - `summary`: one high-level sentence in plain words, naming no code (no `symbol_names`), e.g. "Does not take a view where it could.";
  - `rule`: the rule it breaks, with its document and section;
  - `claim`: what is wrong, in a sentence or two, naming the code;
  - `evidence`: the code, doc, or run (input and output) that proves it, as a list with one piece per item (a `file:line` and its code, a doc quote, or a run), not one string joined by `;`;
  - `fix`: one sentence.
- `searched`: what you searched for, when your rules ask for it.
- `not_checked`: what you could not check, and why.

Every field is required, except `orchestrator`, `id` and `contradicts`, which only a merged report has. Lists may be empty: no findings means "nothing found".

When done, run `python3 scripts/report.py validate <Report>` from this file's directory,
and fix the report until it passes.
Then reply with the report's path only.
