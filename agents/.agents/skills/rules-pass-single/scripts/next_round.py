#!/usr/bin/env python3
"""Readies the state file for the next round, and prints its file groups: one line of files per editor.

Usage: next_round.py <state file> <ruleset>...

The rulesets are those of the run, in order. Run it before every round, while no editor is running.
Prints nothing once every entry is done. On the way, it validates the state file and:
- appends a `[MOVEDFROM]` to the target of every new `[MOVETO]`, and marks the MOVETO `(linked)`.
  A target without an entry gets a new one: the comment that starts at that line,
  or an empty original, which write-back inserts above that line.
- gives `[MANUAL]` to an entry that already had MAX_SUGGESTIONS suggestions, by any ruleset.
- gives a `[DEL]` of a `SAFETY:` comment a `[REFUSED:...]`, so the next editor rewrites it instead.
"""

import math
import os
import shlex
import sys

from state import MOVETO, RULESETS, Entry, comment_blocks, dedent, locked, pending_rulesets, read_state, validate, write_state

MAX_SUGGESTIONS = 6
REFUSED = "[REFUSED: a SAFETY: comment cannot be deleted; rewrite it instead]"
# shortcut: guessed sizes, tune them once runs show how long an editor takes per entry.
GROUP_SIZE = 10
MAX_GROUPS = 6


def link_moves(entries: list[Entry]) -> None:
    by_place = {(e.path, e.line): e for e in entries}
    for entry in list(entries):
        for i, line in enumerate(entry.body):
            if not (m := MOVETO.fullmatch(line)):
                continue
            path, row, text = os.path.relpath(m[1]), int(m[2]), m[3]
            if not os.path.isfile(path):
                sys.exit(f"{entry.path}:{entry.line}: MOVETO target {path} does not exist")
            target = by_place.get((path, row))
            if target is None:
                block = next((b for b in comment_blocks(path) if b.start == row), None)
                target = Entry(path, row, dedent(block.lines) if block else [])
                entries.append(target)
                by_place[(path, row)] = target
            target.body.append(f'[MOVEDFROM:{entry.path}:{entry.line} "{text}"]')
            entry.body[i] = f"{line} (linked)"


def groups(counts: dict[str, int]) -> list[list[str]]:
    """Packs whole files, in order, into groups of about GROUP_SIZE entries, with at most MAX_GROUPS groups."""
    size = max(GROUP_SIZE, math.ceil(sum(counts.values()) / MAX_GROUPS))
    out: list[list[str]] = []
    total = size
    for path, count in counts.items():
        if total >= size:
            out.append([])
            total = 0
        out[-1].append(path)
        total += count
    return out


def main() -> None:
    order = sys.argv[2:]
    if len(sys.argv) < 3 or not set(order) <= set(RULESETS):
        sys.exit(__doc__)
    state = sys.argv[1]
    with locked(state):
        entries = read_state(state)
        validate(entries)
        link_moves(entries)
        counts: dict[str, int] = {}
        for entry in entries:
            if entry.is_safety_deleted():
                entry.body.append(REFUSED)
            if not pending_rulesets(entry, order):
                continue
            if entry.suggestions() >= MAX_SUGGESTIONS:
                entry.body.append("[MANUAL]")
            else:
                counts[entry.path] = counts.get(entry.path, 0) + 1
        write_state(state, entries)
    for group in groups(counts):
        print(" ".join(shlex.quote(p) for p in group))


if __name__ == "__main__":
    main()
