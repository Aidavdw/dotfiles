#!/usr/bin/env python3
"""Writes a new state file with every piece of text in the given files or directories, and prints its path.

Usage: collect_file.py --text <comments|prose> <path>...

`comments` collects the comments of `.rs` and `.py` files, `prose` the longer text of `.md` files.
Directories are walked through `git ls-files`, so ignored files are skipped.
"""

import argparse
import os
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
    entries = [entry_for(path, block) for path in files(args.paths, EXTENSIONS[args.text]) for block in find(path)]
    print(new_state(entries))
    print(f"{len(entries)} entries")


if __name__ == "__main__":
    main()
