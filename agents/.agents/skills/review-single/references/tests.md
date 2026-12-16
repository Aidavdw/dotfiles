# Tests

Review the tests of the behaviour the scope adds or changes.
Read the tests themselves, and the code before the change (`git show`, `git diff`) to reason about them.

## What to check

- **Coverage**: does each new behaviour have a test?
  Do the tests cover its edges: empty input, nulls, everything filtered out, a single item or partition,
  a literal versus a column argument, nested types, and the edges your `Context` lists?
- **Regression tests**: would each new regression test fail without the change?
  Reason it through on the code before the change.
- **Names**: does each test check the property it is named for?
- **Changed tests**: changed expected values, and deleted or skipped tests. Is the reason sound?

Each finding's `claim` names the behaviour left untested, or the bug a weak test would let through.

## Severity

- *blocker*: a deleted, skipped or changed test that hides a wrong result.
- *should fix*: new behaviour with no test, a regression test that passes without the change,
  and a test that does not check what it is named for.
- *question*: a changed expected value whose reason the change does not show.
