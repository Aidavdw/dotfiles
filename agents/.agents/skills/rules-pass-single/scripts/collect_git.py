#!/usr/bin/env python3
"""Writes a new state file with every piece of text a git diff touches, and prints its path.

Usage: collect_git.py --text <comments|prose> (<diff argument, e.g. main...HEAD, HEAD~1..HEAD, HEAD> | --fork-point)

`comments` collects the comments of `.rs` and `.py` files, `prose` the longer text of `.md` files.
A piece of text is in scope if one of its lines, or the signature of the item a comment documents, is in a hunk.
Without `..` the diff is against the working tree, so untracked files are in scope too.
With `--fork-point`, a parent that is not the default branch gets a warning with the entry count against the default branch.
"""

import argparse
import os
import re
import subprocess
from pathlib import Path

from fork_point import fork_point, git, other_parent
from state import EXTENSIONS, FINDERS, Entry, entry_for, new_state


def changed_lines(diff_arg: str, extensions: tuple[str, ...]) -> dict[str, set[int] | None]:
    """The changed lines per file, where None means the whole file."""
    root = Path(git("rev-parse", "--show-toplevel"))
    globs = [f"*{ext}" for ext in extensions]
    diff = subprocess.run(
        ["git", "diff", "-U0", "--no-color", "--no-ext-diff", diff_arg, "--", *globs],
        capture_output=True, text=True, check=True, cwd=root,
    ).stdout
    changed: dict[str, set[int] | None] = {}
    path = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            path = None if line == "+++ /dev/null" else os.path.relpath(root / line[6:])
            if path:
                changed.setdefault(path, set())
        elif path and (m := re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)):
            start, count = int(m[1]), int(m[2] or 1)
            changed[path].update(range(start, start + count))
    if ".." not in diff_arg:
        for name in git("-C", str(root), "ls-files", "--others", "--exclude-standard", "--", *globs).splitlines():
            changed[os.path.relpath(root / name)] = None
    return changed


def collect(diff_arg: str, text: str) -> list[Entry]:
    entries = []
    for path, lines in changed_lines(diff_arg, EXTENSIONS[text]).items():
        for block in FINDERS[text](path):
            span = set(range(block.start, block.start + len(block.lines))) | set(block.item)
            if lines is None or span & lines:
                entries.append(entry_for(path, block))
    return entries


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--text", choices=FINDERS, required=True)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("diff", nargs="?")
    scope.add_argument("--fork-point", action="store_true")
    args = parser.parse_args()
    arg = args.diff
    if args.fork_point:
        arg, branch = fork_point()
        print(f"fork point: {arg} ({branch})")
    entries = collect(arg, args.text)
    print(new_state(entries))
    print(f"{len(entries)} entries")
    if args.fork_point and (other := other_parent(branch)):
        count = len(collect(other[0], args.text))
        print(f"warning: {branch} is not the default branch. Against {other[1]} there are {count} entries:"
              f" collect_git.py --text {args.text} {other[0]}")


if __name__ == "__main__":
    main()
