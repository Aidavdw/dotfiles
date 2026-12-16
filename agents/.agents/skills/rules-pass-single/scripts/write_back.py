#!/usr/bin/env python3
"""Writes the verdicts of a finished state file back into the source files.

Usage: write_back.py <state file> <every ruleset of the run>...

Fails without writing anything if a ruleset has not approved an entry's latest text
(and no ruleset gave it a final `[DEL]`, `[RENAME]`, or `[MANUAL]`), a MOVETO is unlinked, a file changed,
or a Python file would no longer parse.
Each file is edited back to front, so earlier line numbers stay valid.
Prints a count per verdict, every `[RENAME]` for the orchestrator to apply,
every `[MANUAL]`, and the codes lines of every entry it changed (all by their line before writing).
"""

import ast
import re
import sys
from collections import defaultdict
from pathlib import Path

from state import CODES, MOVETO, RULESETS, Entry, is_separator, pending_rulesets, read_state, sole_docstrings, validate


def replacement(entry: Entry, state: str) -> list[str] | None:
    """The new lines for the original, or None to leave it as is."""
    verdict = entry.last
    if verdict.startswith("[OK:"):
        return None if entry.current == entry.original else entry.current
    if verdict == "[MANUAL]":
        # Keep the last approved text, which stays valid code, behind one marker line; the candidates stay in the state file.
        kept = entry.approved
        note = f"FIXME(rules-pass): did not converge, see {state} {entry.path}:{entry.line}"
        if entry.path.endswith(".md"):
            if kept and kept[0].lstrip().startswith("|"):
                return kept  # a comment line would break the table
            return [f"<!-- {note} -->", *kept]
        # Above the doc, not inside it, so it is not published and a docstring stays the first statement.
        return [f"{'#' if entry.path.endswith('.py') else '//'} {note}", *kept]
    return []


def item_line(lines: list[str], entry: Entry) -> str:
    """The line of the item a renamed comment documents: the next code line, or the `def` above a docstring."""
    start, end = entry.line - 1, entry.line - 1 + len(entry.original)
    if re.match(r"[rRbBuUfF]*('''|\"\"\")", entry.original[0]):
        candidates = reversed(lines[:start])
    else:
        candidates = iter(lines[end:])
    return next((l.strip() for l in candidates if l.strip() and not l.lstrip().startswith("#[")), "?")


def tidy(lines: list[str], i: int) -> int:
    """Drops the separator a deletion at line index `i` left behind: a doubled one, a bare comment marker
    at the edge of its comment, or a blank line at either end of the file. Returns where the gap is now."""
    before = lines[i - 1] if i > 0 else None
    after = lines[i] if i < len(lines) else None

    def bare(line: str | None) -> bool:
        return line is not None and bool(line.strip()) and is_separator(line)

    def blank(line: str | None) -> bool:
        return line is not None and not line.strip()

    def outside(line: str | None, marker: str) -> bool:
        return line is None or is_separator(line) or not line.lstrip().startswith(marker)

    if bare(after) and outside(before, after.strip()):
        del lines[i]
    elif bare(before) and outside(after, before.strip()):
        del lines[i - 1]
        return i - 1
    elif blank(after) and (before is None or blank(before)):
        del lines[i]
    elif after is None and blank(before):
        del lines[i - 1]
        return i - 1
    return i


def main() -> None:
    rulesets = sys.argv[2:]
    if len(sys.argv) < 3 or not set(rulesets) <= set(RULESETS):
        sys.exit(__doc__)
    entries = read_state(sys.argv[1])
    validate(entries)
    unfinished = []
    for e in entries:
        waiting = pending_rulesets(e, rulesets)
        if any(MOVETO.fullmatch(l) for l in e.body):
            waiting.append("next_round.py")
        if waiting:
            unfinished.append(f"{e.path}:{e.line} waits for {', '.join(waiting)}")
    if unfinished:
        sys.exit("unfinished entries, run another round:\n" + "\n".join(unfinished))

    by_file: dict[str, list[Entry]] = defaultdict(list)
    for entry in entries:
        by_file[entry.path].append(entry)
    renames, outputs, errors = [], {}, []
    for path, file_entries in by_file.items():
        text = Path(path).read_text()
        lines = text.splitlines()
        sole = sole_docstrings(path) if path.endswith(".py") else set()
        gap = None  # where the last deletion was, to join it with this one across separators
        for entry in sorted(file_entries, key=lambda e: e.line, reverse=True):
            if entry.last.startswith("[RENAME:"):
                renames.append(f"{path}:{entry.line} {entry.last} item: {item_line(lines, entry)}")
            new = replacement(entry, sys.argv[1])
            if new is None:
                gap = None
                continue
            start = entry.line - 1
            indent = re.match(r"\s*", lines[start] if start < len(lines) else "")[0]
            if entry.line in sole and not any(re.match(r"[rRbBuUfF]*('''|\"\"\")", l) for l in new):
                new = new + ["..."]
            end = start + len(entry.original)
            if not new and gap is not None and all(is_separator(l) for l in lines[end:gap]):
                end = gap  # the paragraphs of a comment are all deleted, so the separators between them go too
            lines[start:end] = [indent + l if l.strip() else "" for l in new]
            gap = tidy(lines, start) if not new else None
        outputs[path] = "\n".join(lines) + ("\n" if text.endswith("\n") else "")
        if path.endswith(".py"):
            try:
                ast.parse(outputs[path])
            except SyntaxError as error:
                errors.append(f"{path}:{error.lineno} (after the write-back): {error.msg}")
    if errors:
        sys.exit("the write-back would break these files, so fix their entries:\n" + "\n".join(errors))
    for path, output in outputs.items():
        Path(path).write_text(output)

    counts: dict[str, int] = defaultdict(int)
    changes = []
    for entry in entries:
        verdict = entry.last.split(":")[0].rstrip("]") + "]"
        if verdict == "[OK]":
            verdict += " unchanged" if entry.current == entry.original else " rewritten"
        counts[verdict] += 1
        if verdict != "[OK] unchanged":
            codes = "; ".join(l for l in entry.body if CODES.fullmatch(l))
            changes.append(f"{entry.path}:{entry.line} {verdict} {codes}".rstrip())
    print("written:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    print("\n".join(renames) if renames else "no renames")
    for entry in entries:
        if entry.last == "[MANUAL]":
            print(f"manual: {entry.path}:{entry.line}")
    if changes:
        print("changed (see `git diff`, undo with `git checkout -p`):", *changes, sep="\n")


if __name__ == "__main__":
    main()
