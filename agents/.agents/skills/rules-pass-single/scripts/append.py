#!/usr/bin/env python3
"""Appends the lines on stdin to the end of one entry of the state file.

Usage: append.py <state file> <path:line of the entry> <<'EOF'
<lines>
EOF

The lines must be an `[OK:<ruleset>]` alone, or a codes line followed by the rest of the verdict.
"""

import sys

from state import CODES, read_state, strip_blank, write_state


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    state, where = sys.argv[1:]
    lines = strip_blank(sys.stdin.read().splitlines())
    if not (len(lines) == 1 and lines[0].startswith("[OK:") or len(lines) > 1 and CODES.fullmatch(lines[0])):
        sys.exit("expected `[OK:<ruleset>]` alone, or a codes line followed by the rest of the verdict")
    entries = read_state(state)
    entry = next((e for e in entries if f"{e.path}:{e.line}" == where), None)
    if entry is None:
        sys.exit(f"no entry {where} in {state}")
    entry.body += lines
    write_state(state, entries)
    print(f"appended to {where}")


if __name__ == "__main__":
    main()
