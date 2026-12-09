# GeoPolars kernel pattern

Review the structure of a GeoPolars kernel against the shape its guide names:
its entry points, dispatch, loop, and how it builds its output.
Allocation, passes and vectorising are for `performance`, and helpers for `helpers`.

## Method

1. **Shape.** Take the kernel's kind from its `Kind` in `Context`, and pick the shape from that kind's guide only:
   the native guide for a native kernel, the GEOS guide for a GEOS kernel.
   PROJ uses the native guide, with the shape "Rewriting the coordinates".
   Name the shape, and the module the guide names as closest.
   Put the shape in `facts`, as `"Shape": "<shape> (closest: <module>)"`.
   If no shape fits, that is a *question*.
2. **Diff.** Compare the kernel against the sketch of its shape, rule by rule:
   entry points, dispatch, the loop, and how the output is built.
   The closest module is only there to orient you; it may itself be off.
3. **Dispatch chain.** Follow each argument of the kernel from the plugin (`geopolars/src/expr/`),
   through `geopolars-core`, to the loop,
   and check every step against "Dispatch".

## Severity

- *should fix*: a broken rule.
  This includes an `Untrimmed` view whose kernel walks a whole level.
- *question*: a trimmed view that the kernel only reaches through the offsets of its rows
  (whether the trim matters needs a benchmark),
  and anything the guides do not cover.
