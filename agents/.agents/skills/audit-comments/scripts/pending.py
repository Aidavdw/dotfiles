#!/usr/bin/env python3
"""Prints every entry of the state file that `mode` has not finished, and validates the file.

Usage: pending.py <state file> <necessity|duplication|style>

An entry that already had 3 passes in this mode gets `[MANUAL]` instead.
Prints nothing once the mode is done.
"""

import sys

from state import MODES, read_state, validate, write_state

MAX_PASSES = 3


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[2] not in MODES:
        sys.exit(__doc__)
    state, mode = sys.argv[1:]
    entries = read_state(state)
    validate(entries)
    pending, capped = [], False
    for entry in entries:
        if entry.is_done(mode):
            continue
        if entry.passes(mode) >= MAX_PASSES:
            entry.body.append("[MANUAL]")
            capped = True
        else:
            pending.append(entry)
    if capped:
        write_state(state, entries)
    print("\n".join(e.render() for e in pending), end="")


if __name__ == "__main__":
    main()
