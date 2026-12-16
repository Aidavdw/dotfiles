#!/usr/bin/env python3
"""Prints `<sha> <branch>`: where HEAD forked off its nearest parent branch.

The parent is the branch, other than this one or its remote copies,
with the fewest commits from the merge base to HEAD, skipping branches at 0.
A sibling branch that shares commits with HEAD can win, so when the parent is not the default branch,
it warns on stderr with the default branch's merge base: ask the user which one to use.
"""

import subprocess
import sys


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True).stdout.strip()


def short(ref: str) -> str:
    """The branch name of a ref, without its remote."""
    remotes = tuple(f"{r}/" for r in git("remote").split())
    return ref.split("/", 1)[1] if ref.startswith(remotes) else ref


def default_branch() -> str | None:
    ref = git("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    return ref or next((b for b in ("main", "master") if git("rev-parse", "--verify", "-q", b)), None)


def fork_point() -> tuple[str, str]:
    current = git("branch", "--show-current")
    best = None
    for ref in git("for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes").splitlines():
        name = short(ref)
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


def other_parent(branch: str) -> tuple[str, str] | None:
    """The default branch and its merge base with HEAD, if `branch` is not the default branch."""
    default = default_branch()
    if default is None or short(default) == short(branch):
        return None
    base = git("merge-base", "HEAD", default)
    return (base, default) if base else None


if __name__ == "__main__":
    sha, branch = fork_point()
    print(sha, branch)
    if other := other_parent(branch):
        print(f"warning: {branch} is not the default branch; {other[1]} forks at {other[0]}", file=sys.stderr)
