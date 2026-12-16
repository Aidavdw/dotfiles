#!/usr/bin/env python3
"""Appends the verdict on stdin, by one ruleset, to the end of one entry of the state file.

Usage: append.py <state file> <ruleset> <path:line of the entry> <<'EOF'
<lines>
EOF

The lines must be an `[OK:<ruleset>]` alone, or a codes line followed by the rest of the verdict.
The codes line gets the ruleset in front, e.g. `comment-style: S1 P1`.
"""

import sys

from state import CODES, RULESETS, locked, read_state, strip_blank, write_state


def main() -> None:
    if len(sys.argv) != 4 or sys.argv[2] not in RULESETS:
        sys.exit(__doc__)
    state, ruleset, where = sys.argv[1:]
    lines = strip_blank(sys.stdin.read().splitlines())
    if lines and lines[0].startswith(f"{ruleset}: "):
        lines[0] = lines[0].removeprefix(f"{ruleset}: ")
    verdict = lines == [f"[OK:{ruleset}]"] or len(lines) > 1 and (m := CODES.fullmatch(lines[0])) and not m[1]
    # One verdict per call, so a ruleset cannot approve its own suggestion.
    if not verdict or any(CODES.fullmatch(l) or l.startswith("[OK:") for l in lines[1:]):
        sys.exit(f"expected `[OK:{ruleset}]` alone, or one codes line followed by the rest of the verdict")
    if len(lines) > 1:
        lines[0] = f"{ruleset}: {lines[0]}"
    with locked(state):
        entries = read_state(state)
        entry = next((e for e in entries if f"{e.path}:{e.line}" == where), None)
        if entry is None:
            sys.exit(f"no entry {where} in {state}")
        entry.body += lines
        write_state(state, entries)
    print(f"appended to {where}")


if __name__ == "__main__":
    main()
