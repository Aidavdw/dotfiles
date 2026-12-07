#!/usr/bin/env python3
"""Writes a new state file with every comment a git diff touches, and prints its path.

Usage: collect_git.py <diff argument, e.g. main...HEAD, HEAD~1..HEAD, HEAD> | --fork-point

A comment is in scope if one of its lines, or the signature of the item it documents, is in a hunk.
Without `..` the diff is against the working tree, so untracked files are in scope too.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

from fork_point import fork_point, git
from state import comment_blocks, entry_for, new_state


def changed_lines(diff_arg: str) -> dict[str, set[int] | None]:
    """The changed lines per file, where None means the whole file."""
    root = Path(git("rev-parse", "--show-toplevel"))
    diff = subprocess.run(
        ["git", "diff", "-U0", "--no-color", "--no-ext-diff", diff_arg, "--", "*.rs", "*.py"],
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
        for name in git("-C", str(root), "ls-files", "--others", "--exclude-standard", "--", "*.rs", "*.py").splitlines():
            changed[os.path.relpath(root / name)] = None
    return changed


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    arg = sys.argv[1]
    if arg == "--fork-point":
        arg, branch = fork_point()
        print(f"fork point: {arg} ({branch})")
    entries = []
    for path, lines in changed_lines(arg).items():
        for block in comment_blocks(path):
            span = set(range(block.start, block.start + len(block.lines))) | set(block.item)
            if lines is None or span & lines:
                entries.append(entry_for(path, block))
    print(new_state(entries))
    print(f"{len(entries)} comments")


if __name__ == "__main__":
    main()
