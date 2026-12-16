#!/usr/bin/env python3
"""Prints every entry in the given files that a ruleset has not approved since its last change.

Usage: pending.py <state file> <ruleset>... --files <path>...

The rulesets are those of the run, in order. Each entry is preceded by a `Pending:` line listing the ones it waits for.
Prints nothing once the files are done. Changes nothing: `next_round.py` marks the state file.
"""

import argparse

from state import RULESETS, locked, pending_rulesets, read_state


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("state")
    parser.add_argument("rulesets", nargs="+", choices=RULESETS)
    parser.add_argument("--files", nargs="+", required=True)
    args = parser.parse_args()
    with locked(args.state, exclusive=False):
        entries = read_state(args.state)
    for entry in entries:
        waiting = pending_rulesets(entry, args.rulesets)
        if entry.path in args.files and waiting:
            print(f"Pending: {', '.join(waiting)}\n{entry.render()}")


if __name__ == "__main__":
    main()
