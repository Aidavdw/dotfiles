# Comment rules: duplication

A fact lives in one place.
These rules find comments that repeat what is already written elsewhere, or what every reader already knows.

Text: `comments`.

## What you may change

Cut, and replace repetitions with references.
If you cut a fact because it is already written down elsewhere, and leave no reference to it in the text,
cite where it is on the codes line, e.g. `C3 (see src/parts.rs:12)`.
A fact that belongs elsewhere (a C3 central place, or C5) moves there:
add `[MOVETO:path/to/file.rs:40 "the fact, as one line of plain text"]`, and drop the fact from this comment.
The line is where the target comment starts, or where a new comment should be inserted.
The editor of the target writes the fact into its own comment.
Every sentence you do not cut stays exactly as it is, even if it reads badly:
the style pass handles that.

## Document only deviations from convention

Leave out behaviour every reader already expects **[C2]**.
A `None` or null contributes nothing, empty input gives empty output, and so on.
That is the whole point of passing an `Option`, and it means the same thing everywhere.
The line "A null row of `parts_added` adds nothing." can therefore go.
Only document it when the function deviates from the convention.

## Reference instead of repeating

If function `foo` has a limitation, that belongs in its doc comment.
You don't have to now repeat that limitation where you call `foo` **[C3]**.

If you need to repeat information, prefer *referencing* other things instead.
When wrapping functions, you may simply use a `see [foo]`.
Prefer referencing to things that are part of the API rather than the other way around.

The same goes for functions that only differ a little bit.
In the doc comment, refer to the other functions, and then describe what this does differently.
A thin wrapper around a large helper refers to it with `see [helper]`,
and only says what it does differently.

If one small part (such as an argument) is already described on another function or place,
refer to it on its own line, naming the argument:

```rust
/// `ccw_outer`: see [`OverlayPairs::into_polygons`]
pub fn into_multi_polygons(
    self,
    ccw_outer: bool,
) {}
```

If we have a central reference document (e.g. a README),
then that is our source of truth.
If information is already there,
you should **not** repeat it again elsewhere as e.g. a module comment **[C3]**.

If you have moved something to a central place,
it should be clear that that information pertains to this unit.
If only 20% of the functions are affected by it, you should reference explicitly.
If the information in the central place clearly affects (almost) all functionality,
then you don't have to explicitly link it.
Consider it a 'you must know this to read this module at all' in such a case.

### Invariants

If an invariant is already documented on a type or function the doc links to,
link to it instead of restating it **[C3]**.
A helper neither restates nor links the invariants it inherits from its caller **[C3]**.

### Bindings to user-facing functions

The user-facing doc is the source of truth.
A function that only binds a user-facing one simply refers to it,
e.g. "Implements the Python `buffer`."
A function that does more than bind does not restate the user-facing behaviour either **[C3]**.
It refers to the user-facing function, and then adds what its own caller needs,
usually preconditions and the shape of its input and output.

For example, before:

```rust
/// Every row buffered by `distance`, forwarded to GEOS, as a polygon.
/// A NaN or infinite distance fails like a GEOS error,
/// as does a negative one with a single `side`.
/// This is for a point, linestring or polygon.
/// A distance of at most 0 gives an empty polygon for a point or linestring.
/// A negative distance shrinks a polygon.
/// A row that GEOS buffers into several polygons fails like a GEOS error.
/// For a single kind, that only happens with a negative distance.
/// If `ignore_per_row_errors=true`, a row GEOS fails on is null;
/// otherwise its error is returned.
/// If `ccw_outer=true`, every ring is reversed, so the exterior runs counter-clockwise.
/// Otherwise it runs clockwise, as GEOS gives it.
pub fn buffer_into_polygons(
    array: &impl ToGeosRows,
    distance: BufferDistance,
    style: &BufferStyle,
    ccw_outer: bool,
    ignore_per_row_errors: bool,
    early_finite_check: bool,
) -> GeoComputeResult<PolygonArray> {
```

Almost all of it restates the docstring of the Python `buffer`, which it implements.
After:

```rust
/// Buffers every point, linestring, or polygon into a polygon through GEOS.
/// Implements the Python `buffer` with `allow_splitting=false`, which documents its behaviour.
/// A row that GEOS splits into several polygons therefore fails.
/// [buffer_into_multi_polygons] keeps them instead.
```

## A table is the source of truth

If a comment or doc comment has a table, the table is the source of truth **[C6]**.
Text around the table does not repeat what the table already says.
A fact that fits in the table goes in it, even if that needs a new row or column,
rather than only being written out in the text.
The text only adds what the table cannot hold, such as why its values are what they are.

## Put descriptions close to the action

If a specific function is implemented in a certain way for e.g. performance reasons,
then that should be written at the function, not at the module doc **[C5]**.

If many functions are implemented in the same way for the same reason though,
the rule to not repeat yourself takes precedence.
In such a case, put it in a central place.

## Checklist

Ask of every comment:

1. Does any line state a well-established convention, like "`None` skips an iteration"? Remove it. **[C2]**
2. Is any of it already written down elsewhere: on the callee, the linked type, the user-facing function, or a README? Refer to it instead. **[C3]**
3. Does text around a table repeat the table, or hold a fact that fits in it? **[C6]**
4. Does a module or type doc explain one specific function? Move it there. **[C5]**
