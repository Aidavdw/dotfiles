# Architecture

Judge whether the scope has the right structure, and say so even when it does:
put a one-line judgment in the fact `"Architecture"`.
Compare it with the neighbouring code that solves the same problem.

## What to check

- **Generality**: a special case for one shape of input where a general rule would cover it and its siblings.
- **One source of truth**: a second mechanism beside an existing one, the same decision made in two places,
  and an invariant one function checks and another relies on.
- **Surface**: visibility widened or a shared API changed, and whether the reason holds.
  Generic structures stay generic; matchers for one feature belong in test helpers.
- **Fit**: does it solve the problem the way the neighbouring code solves the same one?

Each finding's `claim` says what goes wrong later because of it: the change that gets harder, or the code a reader gets wrong.

## Severity

- *blocker*: a design that is costly to undo once merged.
- *should fix*: a special case, a second source of truth, or a widened surface without a reason that holds.
- *question*: a structure that may be deliberate, for a reason the change does not show.
