#!/usr/bin/env python3
"""Prints the total weight of the rule codes and how freely the comment may be rewritten.

Usage: score.py <code>...

Weights come from the `[ID, weight N]` markers in every ruleset in references/, so IDs are unique across them.
Repeat a code once per occurrence: `S6 S6` scores twice.
"""

import re
import sys
from state import REFERENCES

BANDS = [
    (12, "write it fresh, then check that every fact of the original is still conveyed"),
    (7, "rewrite the whole text from scratch"),
    (3, "rewrite the flagged sentences, and restructure the text around them"),
    (1, "fix the flagged sentences"),
]


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    text = "".join(p.read_text() for p in REFERENCES.glob("*.md"))
    weights = dict(re.findall(r"\[([A-Z]\d+), weight (\d+)\]", text))
    unknown = [c for c in sys.argv[1:] if c not in weights]
    if unknown:
        sys.exit(f"unknown codes: {' '.join(unknown)}")
    total = sum(int(weights[c]) for c in sys.argv[1:])
    band = next(text for floor, text in BANDS if total >= floor)
    print(f"total {total} -> {band}")


if __name__ == "__main__":
    main()
