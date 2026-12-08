#!/usr/bin/env python3
"""Appends a `[MOVEDFROM]` to the target of every new `[MOVETO]`, and marks the MOVETO `(linked)`.

Usage: link_moves.py <state file>

Run it after every editor pass. A target without an entry gets a new one:
the comment that starts at that line, or an empty original, which write-back inserts above that line.
"""

import os
import sys

from state import MOVETO, Entry, comment_blocks, dedent, read_state, write_state


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    state = sys.argv[1]
    entries = read_state(state)
    by_place = {(e.path, e.line): e for e in entries}
    linked = 0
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
            linked += 1
    if linked:
        write_state(state, entries)
    print(f"{linked} moves linked")


if __name__ == "__main__":
    main()
