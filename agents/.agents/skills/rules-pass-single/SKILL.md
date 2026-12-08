---
name: rules-pass-single
description: Check text against one ruleset (e.g. write-like-human, comment-style) through editor subagents, and write the fixes back.
disable-model-invocation: true
argument-hint: "<ruleset> [comments|prose] [scope: files, directories, or a git range] (default: changes since this branch forked off its parent)"
---

Text is judged by editor subagents through a state file in the temp directory (`$TMPDIR`, else `/tmp`).
You only run the scripts and the editors. Every judgement and edit of the text is theirs.
Paths below are relative to this skill's base directory.
The scripts live in `scripts/`. Run them with `python3`.

The rulesets are the files in `references/`, named without `.md`.
If the user names none, or one that is not there, list them and ask.
Each ruleset says on its `Text:` line which text it applies to: `comments` or `prose`.
Use the one the user names, or else the ruleset's default.

## Collect

Turn the scope into a state file. The script prints its path.

| Scope | Command |
|---|---|
| Nothing named | `collect_git.py --text <text> --fork-point` (say which branch it picked) |
| The last commit | `collect_git.py --text <text> HEAD~1..HEAD` |
| Uncommitted work | `collect_git.py --text <text> HEAD` |
| Compared to a branch or commit | `collect_git.py --text <text> <it>...HEAD` |
| Files or directories | `collect_file.py --text <text> <path>...` |
| One comment or item | `collect_file.py --text <text> <path>:<line>` or `<path>:<first>-<last>` |

If no script fits the scope, write the state file yourself in the same format:
a `## path:line` heading per entry (relative to the cwd), followed by the text without its indentation.

## Run the ruleset

A ruleset approves an entry's latest text, so a suggestion by any ruleset puts the entry back in front of every ruleset.
With several rulesets, take them in turns, so each one judges the text the others changed.
Repeat rounds until `pending.py` prints nothing for every ruleset. In a round, for each ruleset in order:

1. Run `pending.py <state file> <ruleset>`. If it prints nothing, go on to the next ruleset.
   If it reports an invalid state file, an editor damaged an entry: repair it by hand from the source file, then rerun.
2. Spawn one fresh editor and wait for it. Run editors one at a time, as they all append to the same state file.
   In Claude Code, use the `rules-editor` agent type. Elsewhere, any fresh subagent.
   Give it only this prompt:

   ```text
   Instructions: <absolute path to editor.md>
   Ruleset: <ruleset>
   Rules: <absolute path to references/<ruleset>.md>
   State file: <state file>
   Scripts: <absolute path to scripts/>
   ```
3. Run `link_moves.py <state file>` as its own command, not chained to anything that prints the editor's reply.

## Finish

1. Run `write_back.py <state file> <every ruleset of the run>`.
   If it reports unfinished entries, run another round, then run it again.
2. For every `[RENAME]` it prints, rename the item (public items too) and every use of it.
   The printed line numbers are from before the write-back, so find the item by the printed `item:` line.
3. Check that every rewritten table row in the diff still has the table's cells and style, and fix it by hand if not.
4. Report the path of the state file, the count per verdict, and the `file:line` of every `[MANUAL]`.
   A `[MANUAL]` keeps its last approved text in the source, behind one `FIXME(rules-pass)` line.
   Show the user the rewrites it was offered, from its entry in the state file.
