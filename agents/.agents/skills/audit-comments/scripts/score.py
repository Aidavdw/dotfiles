#!/usr/bin/env python3
"""Prints the total weight of the rule codes and how freely the comment may be rewritten.

Usage: score.py <rules file> <code>...

Weights come from the `[ID, weight N]` markers in the rules file.
Repeat a code once per occurrence: `S6 S6` scores twice.
"""

import re
import sys
from pathlib import Path

BANDS = [
    (12, "write it fresh from the code, then check that every fact of the original is still conveyed"),
    (7, "rewrite the whole comment from scratch"),
    (3, "rewrite the flagged sentences, and restructure the comment around them"),
    (1, "fix the flagged sentences"),
]


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    weights = dict(re.findall(r"\[([A-Z]\d+), weight (\d+)\]", Path(sys.argv[1]).read_text()))
    unknown = [c for c in sys.argv[2:] if c not in weights]
    if unknown:
        sys.exit(f"unknown codes: {' '.join(unknown)}")
    total = sum(int(weights[c]) for c in sys.argv[2:])
    band = next(text for floor, text in BANDS if total >= floor)
    print(f"total {total} -> {band}")


if __name__ == "__main__":
    main()
