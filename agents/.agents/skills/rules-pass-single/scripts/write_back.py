#!/usr/bin/env python3
"""Writes the verdicts of a finished state file back into the source files.

Usage: write_back.py <state file>

Fails without writing anything if an entry is unfinished, a MOVETO is unlinked, or a file changed.
Each file is edited back to front, so earlier line numbers stay valid.
Prints a count per verdict, every `[RENAME]` for the orchestrator to apply,
and every `[MANUAL]` (by its line before writing).
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

from state import MOVETO, Entry, read_state, sole_docstrings, validate


def replacement(entry: Entry) -> list[str] | None:
    """The new lines for the original, or None to leave it as is."""
    verdict = entry.last
    if verdict.startswith("[OK:"):
        return None if entry.current == entry.original else entry.current
    if verdict == "[MANUAL]":
        if entry.path.endswith(".md"):
            if entry.original and entry.original[0].lstrip().startswith("|"):
                return None  # an HTML comment would break the table
            return ["<!-- FIXME: rewrite", *entry.body, "-->"]
        prefix = "#" if entry.path.endswith(".py") else "//"
        return [f"{prefix} FIXME: rewrite comment"] + [f"{prefix} {line}".rstrip() for line in entry.body]
    return []


def item_line(lines: list[str], entry: Entry) -> str:
    """The line of the item a renamed comment documents: the next code line, or the `def` above a docstring."""
    start, end = entry.line - 1, entry.line - 1 + len(entry.original)
    if re.match(r"[rRbBuUfF]*('''|\"\"\")", entry.original[0]):
        candidates = reversed(lines[:start])
    else:
        candidates = iter(lines[end:])
    return next((l.strip() for l in candidates if l.strip() and not l.lstrip().startswith("#[")), "?")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    entries = read_state(sys.argv[1])
    validate(entries)
    unfinished = [e for e in entries if not e.is_finished() or any(MOVETO.fullmatch(l) for l in e.body)]
    if unfinished:
        sys.exit("unfinished entries, run another round:\n" + "\n".join(f"{e.path}:{e.line}" for e in unfinished))

    by_file: dict[str, list[Entry]] = defaultdict(list)
    for entry in entries:
        by_file[entry.path].append(entry)
    renames = []
    for path, file_entries in by_file.items():
        text = Path(path).read_text()
        lines = text.splitlines()
        sole = sole_docstrings(path) if path.endswith(".py") else set()
        for entry in sorted(file_entries, key=lambda e: e.line, reverse=True):
            if entry.last.startswith("[RENAME:"):
                renames.append(f"{path}:{entry.line} {entry.last} item: {item_line(lines, entry)}")
            new = replacement(entry)
            if new is None:
                continue
            start = entry.line - 1
            indent = re.match(r"\s*", lines[start] if start < len(lines) else "")[0]
            if entry.line in sole and not (new and re.match(r"[rRbBuUfF]*('''|\"\"\")", new[0])):
                new = new + ["..."]
            lines[start : start + len(entry.original)] = [indent + l if l.strip() else "" for l in new]
        Path(path).write_text("\n".join(lines) + ("\n" if text.endswith("\n") else ""))

    counts: dict[str, int] = defaultdict(int)
    for entry in entries:
        counts[entry.last.split(":")[0].rstrip("]") + "]"] += 1
    print("written:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    print("\n".join(renames) if renames else "no renames")
    for entry in entries:
        if entry.last == "[MANUAL]":
            print(f"manual: {entry.path}:{entry.line}")


if __name__ == "__main__":
    main()
