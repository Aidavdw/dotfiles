# Performance

Review how much work the scope does for its result.
Judge from the code; do not run benchmarks.
Read every helper the scope calls, but only for what it allocates and how many passes it makes:
a helper may be a poor fit because it has to allocate.

## What to check

- **Allocations**: an allocation per item (`Vec`, `String`, `Box`, a `collect` in a loop),
  a clone or copy where a borrow would do,
  an intermediate collection that is only iterated once,
  and a buffer grown piece by piece where its size is known up front.
- **Passes**: more passes over the data than the result needs,
  passes that could be fused, and values computed again that could be computed once.
- **Vectorising**: a simple loop over items that could run over whole arrays or slices,
  so that the compiler can vectorise it.
  A loop that branches per item on a case it could compute through (e.g. a missing or empty value)
  and mask afterwards could be branchless.
- **Loop-invariant work**: a check, branch or lookup inside a loop that could be done once outside it.
- **Complexity**: work that grows faster than it needs to,
  such as a linear search inside a loop, or a quadratic algorithm where a linear one exists.

## Severity

- *should fix*: a broken rule of your authority,
  and an allocation, pass or complexity that can clearly go without a trade-off.
- *consider*: a loop that could be vectorised or made branchless.
- *question*: anything only a benchmark could settle,
  and an allocation that may be a deliberate trade-off.
