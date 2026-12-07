---
name: audit-comments
description: Audit Rust and Python code comments against every comment rule through editor subagents, and write the fixes back. Use to audit, review, or fix existing comments.
argument-hint: "[scope: files, directories, or a git range] (default: changes since this branch forked off its parent)"
---

Comments are judged by editor subagents, one mode at a time, through a state file in `/tmp`.
You only run the scripts and the editors. Every judgement and edit of a comment is theirs.
The scripts live in `scripts/` in this skill's base directory. Run them with `python3`.

The full audit runs the modes `necessity`, `duplication`, and `style`, in that order, on one state file:
collect once, run each mode in turn without going back to an earlier one, and finish once, after `style`.
The `comment-necessity`, `comment-duplication`, and `comment-style` skills collect, run only their own mode, and finish.

## Collect

Turn the scope into a state file. The script prints its path.

| Scope | Command |
|---|---|
| Nothing named | `collect_git.py --fork-point` (say which branch it picked) |
| The last commit | `collect_git.py HEAD~1..HEAD` |
| Uncommitted work | `collect_git.py HEAD` |
| Compared to a branch or commit | `collect_git.py <it>...HEAD` |
| Files or directories | `collect_file.py <path>...` |

If no script fits the scope, write the state file yourself in the same format:
a `## path:line` heading per comment (relative to the cwd), followed by the comment without its indentation.

## Run one mode

Repeat until `pending.py` prints nothing:

1. Run `pending.py <state file> <mode>`.
   If it reports an invalid state file, an editor damaged an entry: repair it by hand from the source file, then rerun.
2. Spawn one fresh editor and wait for it. Run editors one at a time, as they all append to the same state file.
   In Claude Code, use the `comment-editor` agent type. Elsewhere, any fresh subagent.
   Give it only this prompt:

   ```text
   Instructions: <absolute path to editor.md in this skill's base directory>
   Mode: <mode>
   Rules: <absolute path to the rules.md of the comment-<mode> skill>
   State file: <state file>
   Scripts: <absolute path to scripts/>
   ```
3. Run `link_moves.py <state file>`.

## Finish

1. Run `write_back.py <state file>`.
   If it reports unfinished entries, run another round of the last mode.
2. For every `[RENAME]` it prints, rename the item (public items too) and every use of it.
   The printed line numbers are from before the write-back, so find the item by the printed `item:` line.
3. Report the path of the state file, the count per verdict, and the `file:line` of every `[MANUAL]`.
