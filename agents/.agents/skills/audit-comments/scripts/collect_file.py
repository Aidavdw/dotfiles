#!/usr/bin/env python3
"""Writes a new state file with every comment in the given files or directories, and prints its path.

Usage: collect_file.py <path>...

Directories are walked through `git ls-files`, so ignored files are skipped.
"""

import os
import subprocess
import sys

from state import comment_blocks, entry_for, new_state


def files(paths: list[str]) -> list[str]:
    out = []
    for path in paths:
        if os.path.isdir(path):
            listed = subprocess.run(["git", "ls-files", "--", path], capture_output=True, text=True, check=True)
            out += [p for p in listed.stdout.splitlines() if p.endswith((".rs", ".py"))]
        else:
            out.append(path)
    return out


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    entries = [entry_for(path, block) for path in files(sys.argv[1:]) for block in comment_blocks(path)]
    print(new_state(entries))
    print(f"{len(entries)} comments")


if __name__ == "__main__":
    main()
