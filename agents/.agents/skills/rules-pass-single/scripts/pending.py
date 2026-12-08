#!/usr/bin/env python3
"""Prints every entry of the state file that `ruleset` has not approved since its last change, and validates the file.

Usage: pending.py <state file> <ruleset, a file in references/ without .md>

An entry that already had MAX_SUGGESTIONS suggestions, by any ruleset, gets `[MANUAL]` instead.
A `[DEL]` of a `SAFETY:` comment gets a `[REFUSED:...]`, so the next editor rewrites it instead.
Prints nothing once the ruleset is done.
"""

import sys

from state import RULESETS, read_state, validate, write_state

MAX_SUGGESTIONS = 6
REFUSED = "[REFUSED: a SAFETY: comment cannot be deleted; rewrite it instead]"


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[2] not in RULESETS:
        sys.exit(__doc__)
    state, ruleset = sys.argv[1:]
    entries = read_state(state)
    validate(entries)
    pending, changed = [], False
    for entry in entries:
        if entry.is_safety_deleted():
            entry.body.append(REFUSED)
            changed = True
        if entry.is_done(ruleset):
            continue
        if entry.suggestions() >= MAX_SUGGESTIONS:
            entry.body.append("[MANUAL]")
            changed = True
        else:
            pending.append(entry)
    if changed:
        write_state(state, entries)
    print("\n".join(e.render() for e in pending), end="")


if __name__ == "__main__":
    main()
