# Comment rules: writing style

Text: `comments`.

These rules are about how a comment reads, not about what it says.
They only cover what is specific to code comments:
also apply every rule of `write-like-human.md`, next to this file, and score its codes the same way.
Every rule has an ID and the weight it scores, e.g. **[S1, weight 2]**.

## What you may change

Rewrite as freely as the score allows.
Reorder, merge, or split sentences, change their subjects, and drop the wording entirely if it helps.
A long comment may be split into paragraphs, bullet points, or sections, one per topic:
a comment that reads well matters more than staying close to the original.

## Doc comments explain, they do not enumerate

A doc comment is a short piece of guiding text for the caller,
not a list of every fact you know about the function.

### Open with what the function does

The first sentence says what the function *does*, in terms of the domain **[S1, weight 2]**.
It is also the summary rustdoc shows in listings, so it has to stand on its own.
Do not open with an argument name, or with a description of the output's layout.
"Every row of `base`, followed by the items on the same row of `added`." describes the result
and throws two argument names and a new term at the reader before they know what is going on.
"Performs a per-row concatenation of parts onto a base geometry." tells them.
This holds for a long comment split into paragraphs too.

### Order: what it does, surprises, preconditions

Order the sentences as: what it does, then behaviour the caller would not expect,
then what the caller must guarantee (equal lengths, matching dimensions) **[S9, weight 2]**.
Separate the preconditions with a blank line.

```rust
/// Performs a per-row concatenation of parts
/// (the rings of a polygon, or the linestrings of a multilinestring)
/// onto a base geometry.
/// Only the parts set in `base_keep` and `parts_keep` are kept,
/// so without `parts_added` this only filters `base_geometry`.
///
/// `base_geometry` and `parts_added` must have the same length and dimension.
/// `output_validity` must mark every null row of `base_geometry` as null.
pub(super) fn concatenate_parts_onto_geometry<const N: usize>(
    base_geometry: Nested<N>,
    base_keep: Option<&Bitmap>,
    parts_added: Option<Nested<N>>,
    parts_keep: Option<&Bitmap>,
    output_validity: Option<Bitmap>,
) -> Built<N> {
```

A line that refers to another place for one argument, like "`ccw_outer`: see [`OverlayPairs::into_polygons`]",
stands on its own: it does not break H1 of `write-like-human.md`.

### Say what an argument does to the result

When a sentence mentions an argument, the reader must come away knowing what effect it has **[S7, weight 2]**.
"The rows are null where `validity` says." and "The output is null where `validity` is unset."
name the argument, but leave the reader guessing what it is and where it comes from.
If you cannot state an argument's role plainly, read the code until you can.

Naming arguments is fine when the sentence is about them, as in a precondition:
"`base_geometry` and `parts_added` must have the same length and dimension."

### Describing booleans

When describing a boolean parameter (or const generic), write it with its value **[Y7, weight 1]**:
"`listed=false`", not "if not `listed`".
Where it goes in the sentence is covered by H4 of `write-like-human.md`.

## Checklist

Ask of every comment:

1. Does the first sentence say what the function does, without starting from an argument name? **[S1]**
2. For every argument mentioned: would a reader who has not seen the body know what it does? **[S7]**
3. Are the sentences ordered as what it does, surprises, then preconditions? **[S9]**
4. Is every boolean written with its value? **[Y7]**
5. Then the checklist of `write-like-human.md`.
