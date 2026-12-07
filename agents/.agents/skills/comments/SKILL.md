---
name: comments
description: Rules for writing code comments and doc comments, for deciding whether an item needs a doc comment and how long it may be, and for naming functions. Use whenever you write, edit or review a comment, doc comment, module doc or markdown prose, or name a function. A review has a clean-context auditor score every comment and markdown paragraph against the rules, then rewrites each comment as aggressively as its score demands.
argument-hint: "[scope: a crate, directory or file, or all the changes since a certain commit] (default: all changes since this branch forked off its parent branch)"
---

The rules live in `rules.md`, in this skill's base directory.

## Writing comments

When you write or edit a comment or markdown prose, or name a function, read `rules.md` first and follow it.
Run its checklist over what you wrote before you finish.
This needs no audit.

## Reviewing comments

When the skill is invoked directly, or you are asked to review or fix comments,
run the two passes below.
Change nothing before the audit is in.

### Which code

The scope is what the user names.
If they name nothing, take `git diff <fork point>`.
The fork point is `git merge-base HEAD <branch>` for the branch,
other than this one or its remote copies,
with the fewest commits from merge base to `HEAD`, skipping branches at 0.
Say which branch you picked.

For a diff, the scope is every comment the diff adds or changes,
every doc comment of an item whose signature or body the diff changes,
every function name the diff adds or changes,
and every paragraph, list, or table the diff adds or changes in a markdown file.
For named paths, it is every comment, function name, and markdown paragraph, list, or table in them.
From here on, "comment" also means such a paragraph, list, or table.

### Pass 1: the audit

Spawn one auditor with the Agent tool, as the `comment-auditor` agent type.
It runs at medium effort, and already knows the audit format.
Give it only this prompt:

```text
Rules: <absolute path to rules.md>
Target: <the git range, e.g. `git diff abc123`, or the paths>
In scope: <the scope definition from "Which code" that applies>
Output file: <scratchpad>/comment-audit.md
```

Do not tell it who wrote the code, why, or what the conversation was about,
and do not summarise the rules for it: it reads `rules.md` itself.

### Pass 2: the rewrite

Read the audit, and handle every comment with a total above 0.

Act on every violation.
Dismiss one only when the audit is factually wrong (e.g. it miscounted the callers),
and note the reason for the report.
A dismissed violation no longer counts towards the total.

Then, in this order:

1. **G1 or G2:** delete the comment. Nothing else about it matters.
2. **W1:** fix or remove the wrong claim first, then continue with its band.
3. **Band:** rewrite the comment as aggressively as its total demands.

| Total | Rewrite |
|---|---|
| 1 to 2 | Fix the flagged sentences |
| 3 to 6 | Rewrite the flagged sentences, and restructure the comment around them |
| 7 to 11 | Rewrite the whole comment from scratch |
| 12 or more | For prose, rewrite it from scratch. For a comment, write it fresh from the code, the gate, and the budget. Then check the old comment for facts the caller needs, and add back only those that fit the budget. Consider whether it belongs a tier lower |

Rename internal items flagged under N rules.
Only propose renames of public items, as those change the API.

#### Rewrite freely

You may rewrite a comment from scratch, whatever its band.
Reorder, merge, or split its sentences, change their subjects, and drop its wording entirely.
Don't settle for minor edits that keep a bad structure intact:
a comment that reads well matters more than staying close to the original.

Below 12, and for prose in every band, the content stays the same.
Every fact the old comment conveyed must still be conveyed,
unless the rules say it should go (e.g. a restated convention or an implementation detail).
From 12, the budget of a comment wins over keeping facts.

Never add claims you have not checked against the code.

### Re-audit

Spawn a fresh `comment-auditor` with the same prompt,
with the comments you rewrote (not the ones you deleted) as the scope,
listed by their new `file:line`,
and `comment-reaudit.md` as the output file.
Fix what it finds the same way, using the band of each new total.
Do not audit a third time.

### Report

Give the paths to both audits, then a table of every comment with a total above 0:

| Location | Before | Action | After |
|---|---|---|---|
| `src/foo.rs:42` | 9 | Rewritten from scratch | 0 |

"After" is the total from the re-audit, or "deleted".
Say how many comments scored 0.
Then list every dismissed violation with its reason,
and every public rename you propose.
