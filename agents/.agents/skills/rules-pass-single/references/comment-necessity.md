# Comment rules: necessity and correctness

Only add comments that actually add something.
These rules decide whether a comment, or a sentence in it, should exist at all, and whether it is true.

Text: `comments`.

## What you may change

Delete a comment, cut the sentences the rules reject, or correct a wrong claim.
When the rules say to rename the item, the verdict is `[RENAME:new_name]`.
Every sentence you do not cut or fix stays exactly as it is, even if it reads badly:
the style pass handles that.

## The Golden Rule

The golden rule to ask yourself is: "Does the comment convey something the code cannot?"
Everything else should follow from this.

The answer is **yes** for:

- the *why* behind a non-obvious mechanism, invariant, or choice;
- a name that says something other than what the thing does.

A regular comment for which the answer is no should not exist **[G2]**.
For doc comments, [the gate](#the-gate) takes its place.

A comment must never claim something the code does not do **[W1]**.

A `SAFETY:` comment is required by convention, so it is never deleted.
Fix a wrong claim in it instead.

## Whether to write a doc comment, and how much

Decide this before writing anything.
Most doc comments that go wrong should not have been written,
or got far more lines than the item deserves.

### The gate

A doc comment on an item that does not pass the gate should not exist **[G1]**.

A **public** item always gets a doc comment,
unless its name and signature already make it fully clear what it does.
Public means reachable from outside the crate or package.
`pub(crate)` and `pub(super)` are internal.

An **internal** item gets no doc comment,
unless at least one of these holds:

- **Signature:** an argument or const generic whose role a reader cannot tell from its name and type,
  and a better name cannot fix that.
  Think of a flag, or an `Option` whose `None` means something unconventional.
- **Reuse:** it is called from 3 or more places, or from another module,
  so readers reach it without the context of its caller.
- **Body:** the body is longer than about 20 lines,
  and the name cannot capture what it does.
- **Regardless of size:** the caller must uphold a precondition (`unsafe`, equal lengths),
  or it behaves differently from what its name suggests.

If your function is named something like `do_action_for_polygons`,
a doc comment like `/// Performs an action [Action] for every polygon`
does not add any information.
Leave such a function without a doc comment.

### The budget

How much a doc comment may say depends on how important the item is.
Every sentence over the budget counts as a separate violation **[B1]**.

| Tier | What it is | Budget |
|---|---|---|
| User-facing | What end users call and read in the published docs, e.g. the Python API | No cap. Covers behaviour, every parameter, errors, and examples |
| Main | The item the module is named after, or exists for | A summary, plus up to about 6 sentences |
| Secondary | Other public items, and internal helpers that pass the gate through reuse | A summary, plus at most 2 sentences |
| Helper | Internal helpers that pass the gate through their signature or body | 1 to 2 sentences in total, about what made it pass the gate |

A large item moves up one tier (but never into User-facing)
if its body is longer than about 50 lines,
or it takes more than about 5 inputs (arguments plus const generics).
It moves up at most once.

A helper's doc comment is never longer than the doc of the function it serves,
unless it was moved up a tier.

Within a budget, keep what the caller is most likely to trip over:
preconditions first, then surprising behaviour, then error cases.
Drop edge cases that follow from the domain,
like a buffer of distance 0 around a point being empty.

A function that implements a user-facing one picks its tier as if the user-facing behaviour did not exist.
User-facing docstrings follow the project's docstring convention for their structure
(e.g. numpydoc sections, or shared `@doc` snippets).
There, a `Parameters` section with one entry per argument is expected.

### Invariants

A public item always states the invariants the caller must uphold.
These do not count towards the budget.

### Types, fields, trait items, and accessors

Types use the same gate and tiers as functions.

A field gets a doc comment only for what its name and type cannot carry **[G1]**:
a unit, an invariant between fields, or a `None` that means something unconventional.
One sentence at most **[B1]**.

Trait items (required methods, associated consts) count as public, whatever their visibility,
as they are a contract for every implementor.
They get the Secondary budget.
Say what the implementor must guarantee, not why the trait was designed this way.

Getters and setters never get a doc comment of their own **[G1]**.
If the field is public, the accessor refers to the field.
If the field is not public (outside the crate) but the accessor is,
the field's sentence lives on the accessor instead.
It should then not name the field, as that is not part of the API.

## Only what the caller needs

Leave out how the function does its work (buffer layout, how many copies it makes, internal helper types),
unless the caller has to act on it **[C1]**.
"The vertices are copied into new buffers, two slices per axis per [CopiedVertices]." is such a line.
This holds for internal functions too: the reader of a doc comment is the person calling the function.
A public doc comment in particular is part of the user contract,
so internal values and mechanisms do not belong in it.
If the implementation needs explaining, it belongs in a regular comment in the body.

## Rename instead of document

Sometimes a doc comment only exists because the name of its item is vague.
Then rename the item, and drop the doc comment.
Rename for no other reason, and keep argument names as they are.

- If the summary you would write is a better description than the item name,
  the name should change **[C4]**. `concatenated` becomes `concatenate_parts_onto_geometry`.
- A function name by itself should be informative enough to get a rough understanding of what it does **[N1]**.
  Don't call a function `polygons`, call it `do_action_for_polygons`.
  Methods don't repeat the type name: `Polygon::has_x`, not `Polygon::polygon_has_x`.
- A function that returns a boolean is named like `is_polygon_valid`, not `valid` **[N3]**.
- A helper with exactly one caller is named after that caller **[N2]**:
  `<caller>_<what>`, e.g. `buffer_into_polygons_reverse_rings`,
  or `<caller>_internal` if the helper is the caller's whole body (such as a generic inner function).
  The name then says where it belongs, so it does not need a doc comment.
  In Rust, do not prefix it with `_` instead: that silences the `dead_code` lint.

## Checklist

Ask of every comment:

1. Does it claim something the code does not do? Fix the claim. **[W1]**
2. Is it a regular comment that conveys nothing the code cannot? Delete it. **[G2]**
3. Is it a doc comment on an item that does not pass [the gate](#the-gate)? Delete it. **[G1]**
4. Would a better item name make the doc comment unnecessary? Rename. **[C4, N1, N2, N3]**
5. Is it within its tier's [budget](#the-budget), and no longer than the doc of the function it serves? **[B1]**
6. Does any line describe how the function works rather than what it does? Remove it. **[C1]**
