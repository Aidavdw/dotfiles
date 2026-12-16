# Correctness

Find bugs in the scope: wrong results, panics, lost order, unsoundness,
and assumptions or invariants that do not hold.
Read past the scope for this: its callers, the traits it implements,
and the neighbouring code that does the same thing.

## What to check

- **The edges**: empty input, nulls, everything filtered out, a single item or partition,
  a literal versus a column argument, nested types, and the edges your `Context` lists.
- **Preconditions**: for each new branch, the precondition it relies on.
  Is it checked where it is relied on, or only in some other function?

## Reproducers

Draft a reproducer for each bug, in the style of the repository's tests and modelled on the existing tests near the code,
so that it can use the suite's fixtures and helpers. Your `Context` may name the spot in the suite it would run from.
Write it next to your `Report`, as `<reviewer>-<n>.<ext>`, and put its path first in the finding's `evidence`.
Run it only if your `Context` allows it; else add "not run" to the `evidence`.

Each finding's `claim` gives the failure scenario: the concrete input or state, and the wrong output or crash it leads to.

## Severity

- *blocker*: a wrong result, a crash, or unsoundness.
- *should fix*: a bug only an unusual but reachable input triggers, and a precondition checked only somewhere else.
- *question*: behaviour that may be intended, which only the author can say.
