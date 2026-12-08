#!/usr/bin/env python3
"""Writes a new state file with every piece of text in the given files or directories, and prints its path.

Usage: collect_file.py --text <comments|prose> <path>...

A path may end in `:line` or `:first-last`, to collect only the text there,
or the doc comment of the item declared there.

`comments` collects the comments of `.rs` and `.py` files, `prose` the longer text of `.md` files.
Directories are walked through `git ls-files`, so ignored files are skipped.
"""

import argparse
import os
import re
import subprocess

from state import EXTENSIONS, FINDERS, entry_for, new_state


def files(paths: list[str], extensions: tuple[str, ...]) -> list[str]:
    out = []
    for path in paths:
        if os.path.isdir(path):
            listed = subprocess.run(["git", "ls-files", "--", path], capture_output=True, text=True, check=True)
            out += [p for p in listed.stdout.splitlines() if p.endswith(extensions)]
        else:
            out.append(path)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--text", choices=FINDERS, required=True)
    parser.add_argument("paths", nargs="+")
    args = parser.parse_args()
    find = FINDERS[args.text]
    entries = []
    for arg in args.paths:
        m = re.fullmatch(r"(.+):(\d+)(?:-(\d+))?", arg)
        if m and not os.path.exists(arg):
            first, last = int(m[2]), int(m[3] or m[2])
            for block in find(m[1]):
                lines = range(block.start, block.start + len(block.lines))
                if any(first <= row <= last for row in [*lines, *block.item]):
                    entries.append(entry_for(m[1], block))
            continue
        entries += [entry_for(path, block) for path in files([arg], EXTENSIONS[args.text]) for block in find(path)]
    print(new_state(entries))
    print(f"{len(entries)} entries")


if __name__ == "__main__":
    main()
