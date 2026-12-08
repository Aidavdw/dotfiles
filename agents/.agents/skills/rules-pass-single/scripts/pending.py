#!/usr/bin/env python3
"""Prints every entry of the state file that `ruleset` has not finished, and validates the file.

Usage: pending.py <state file> <ruleset, a file in references/ without .md>

An entry that already had 3 passes in this ruleset gets `[MANUAL]` instead.
Prints nothing once the ruleset is done.
"""

import sys

from state import RULESETS, read_state, validate, write_state

MAX_PASSES = 3


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[2] not in RULESETS:
        sys.exit(__doc__)
    state, ruleset = sys.argv[1:]
    entries = read_state(state)
    validate(entries)
    pending, capped = [], False
    for entry in entries:
        if entry.is_done(ruleset):
            continue
        if entry.passes(ruleset) >= MAX_PASSES:
            entry.body.append("[MANUAL]")
            capped = True
        else:
            pending.append(entry)
    if capped:
        write_state(state, entries)
    print("\n".join(e.render() for e in pending), end="")


if __name__ == "__main__":
    main()
