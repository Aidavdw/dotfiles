---
name: rules-pass-single
description: Check text against one or more rulesets (e.g. write-like-human, comment-style) through editor subagents, and write the fixes back.
disable-model-invocation: true
argument-hint: "<ruleset>... [comments|prose] [scope: files, directories, or a git range] (default: changes since this branch forked off its parent)"
---

Text is judged by editor subagents through a state file under `${XDG_CACHE_HOME:-~/.cache}/rules-pass/`.
You only run the scripts and the editors. Every judgement and edit of the text is theirs.
Paths below are relative to this skill's base directory. The terms are defined in `GLOSSARY.md`.
The scripts live in `scripts/`. Run them with `python3`.

The rulesets are the files in `references/`, named without `.md`.
If the user names none, or one that is not there, list them and ask.
With several, the run takes them in the order the user gives.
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

If `--fork-point` warns that the parent is not the default branch, show the user both entry counts,
and ask which to use. For the default branch, collect again with the command the warning prints.

If no script fits the scope, write the state file yourself in the same format:
a `## path:line` heading per entry (relative to the cwd), followed by the text without its indentation.

## Run the rulesets

The rulesets judge each entry in the order of the run. A suggestion has to be approved by its own ruleset and every later one,
while the earlier ones keep their approval.
Repeat rounds until `next_round.py` prints nothing. Each round:

1. Run `next_round.py <state file> <every ruleset of the run, in order>` on its own, with no editor running.
   It prints one line of files per editor, or nothing once the run is done.
   If it reports an invalid state file, an editor damaged an entry: repair it by hand from the source file, then rerun.
2. Spawn one fresh editor per line, all at once, and wait for all of them.
   In Claude Code, use the `rules-editor` agent type. In Pi, use `oracle`.
   Elsewhere, any fresh subagent that cannot edit files.
   Give each only this prompt:

   ```text
   Instructions: <absolute path to editor.md>
   Rules, in order: <absolute path to references/<ruleset>.md, for every ruleset of the run>
   State file: <state file>
   Scripts: <absolute path to scripts/>
   Files: <one line printed by next_round.py>
   ```

## Finish

1. Run `write_back.py <state file> <every ruleset of the run, in order>`.
   If it reports unfinished entries, run another round, then run it again.
2. For every `[RENAME]` it prints, rename the item (public items too) and every use of it.
   The printed line numbers are from before the write-back, so find the item by the printed `item:` line.
3. Check that every rewritten table row in the diff still has the table's cells and style, and fix it by hand if not.
4. Report:
   - the path of the state file and the count per verdict;
   - every changed entry it lists, with its codes, and the editors' reasons where they gave one;
   - that `git diff` shows the changes, and `git checkout -p` undoes any of them;
   - the `file:line` of every `[MANUAL]`. A `[MANUAL]` keeps its last approved text in the source, behind one `FIXME(rules-pass)` line.
     Show the user the suggestions it was offered, from its entry in the state file.
