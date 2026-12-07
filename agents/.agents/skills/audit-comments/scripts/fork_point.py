#!/usr/bin/env python3
"""Prints `<sha> <branch>`: where HEAD forked off its nearest parent branch.

The parent is the branch, other than this one or its remote copies,
with the fewest commits from the merge base to HEAD, skipping branches at 0.
"""

import subprocess
import sys


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout.strip()


def fork_point() -> tuple[str, str]:
    current = git("branch", "--show-current")
    best = None
    for ref in git("for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes").splitlines():
        name = ref.split("/", 1)[1] if ref.startswith(tuple(f"{r}/" for r in git("remote").split())) else ref
        if name in (current, "HEAD") or ref.endswith("/HEAD"):
            continue
        base = git("merge-base", "HEAD", ref)
        if not base:
            continue
        count = int(git("rev-list", "--count", f"{base}..HEAD") or 0)
        if count and (best is None or count < best[0]):
            best = (count, base, ref)
    if best is None:
        sys.exit("no parent branch found")
    return best[1], best[2]


if __name__ == "__main__":
    print(*fork_point())
