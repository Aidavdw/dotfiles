# Comment rules: writing style

These rules are about how a comment reads, not about what it says.
Every rule has an ID and the weight it scores, e.g. **[S1, weight 2]**.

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

### Each sentence follows from the previous one

Read the comment top to bottom: every sentence should build on the one before it **[S2, weight 2]**.
If you could shuffle the lines without losing anything, you wrote a list of facts, not an explanation.
Common causes:

- A line that only defines a term from the previous line **[S3, weight 2]**.
  Fold it into that sentence instead, e.g. as a bracketed aside:
  "parts (the rings of a polygon, or the linestrings of a multilinestring)".
- One line per argument. Describe arguments where they matter for what the function does,
  and group the ones that play the same role.
- A consequence or special case written as a separate statement **[S4, weight 2]**.
  Tie it to the sentence it follows from with "so", "only", or "unless",
  e.g. "Only the parts set in `base_keep` and `parts_keep` are kept, so without `parts_added` this only filters `base_geometry`."

There is one exception to this.
A line that refers to another place for one argument, like "`ccw_outer`: see [`OverlayPairs::into_polygons`]",
stands on its own.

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

Short sentences are fine. Disconnected sentences are not.

In function docs, don't chain "the X of Y of Z" **[Y2, weight 1]**.
Split it up, but keep it inside a sentence about what the function does.
Try to not have sentences that are 80% variable names like "`arg1`, where `value_1` is lower than `value_2`" **[Y3, weight 1]**.
Instead, try to group them together. "Filters `arg1` that have a property `value_1 < value_2`".

### Split a long comment into paragraphs

A long comment may be split up, and should be when it covers several topics.
Start a new paragraph (a blank comment line), a bullet point, or a section heading for each topic.
The flow rules above (S2, S4) apply within one paragraph, bullet point, or section:
the first sentence of a new one does not have to follow from the last sentence of the previous one.
The whole comment still opens with what the function does (S1).

### Say what an argument does to the result

When a sentence mentions an argument, the reader must come away knowing what effect it has **[S7, weight 2]**.
"The rows are null where `validity` says." and "The output is null where `validity` is unset."
name the argument, but leave the reader guessing what it is and where it comes from.
If you cannot state an argument's role plainly, read the code until you can.

Naming arguments is fine when the sentence is about them, as in a precondition:
"`base_geometry` and `parts_added` must have the same length and dimension."

### Behaviour first, then the argument that changes it

Describe the default case first, then the argument that changes it **[S5, weight 2]**.
If the default is self-evident, only describe the deviation.
"If `listed=true`, `parts` holds a list of parts per row, otherwise one."
leads with the non-default case and hides the default behind "otherwise".
That a list holds multiple parts is self-evident, so only the deviation is left:
"`parts` only holds a single part per row if `listed=false`."

When an argument interacts with behaviour that needs explaining,
explain that behaviour first, and then how the argument affects it.
Don't write "With `kwargs=`[EmptyParts::Drop], an empty single geometry is dropped like an empty part,
as it becomes the first part of the result."
Write "A single base geometry is turned into a Multi* geometry.
It is therefore also affected by `kwargs=`[EmptyParts::Drop]."

Constructions like "If X, Y, otherwise Z" and "With X, Y, as Z" pack several statements into one indirect sentence.
Split them as [Prefer short sentences](#prefer-short-sentences) describes.

### Write like an engineer

Every sentence must be one a human engineer would write in a code comment **[S8, weight 2]**.
If it is not, rewrite it.

## Spelling

Write comments in British English **[Y8, weight 1]**.
Identifiers keep the American spelling the rest of the code already uses.

## Style

Name things concretely **[Y9, weight 1]**: "the minimum, maximum, null count, and sizes", not "what it records".
Spell terms out, like "number of distinct values" or "counts the entries that fail a specific test", rather than using a loaded single word.

### Oxford comma

Use an Oxford comma when making lists **[Y6, weight 1]**.
"The sum of a, b, and c."

### Describing booleans

When describing a boolean parameter (or const generic), write it with its value **[Y7, weight 1]**:
"`listed=false`", not "if not `listed`".
Where it goes in the sentence is covered in [Behaviour first, then the argument that changes it](#behaviour-first-then-the-argument-that-changes-it).

### Prefer short sentences

Write one statement per sentence, with few commas **[S6, weight 2]**.
Two different statements go in two sentences,
even if that means repeating the (short) subject.

#### Restructure, don't just cut

When you split or fix a sentence, rewrite it.
Don't just cut a sentence at a comma and keep both halves as they were.

A sentence never starts with a conjunction such as "so", "and", "but", "or", or "which" **[Y1, weight 1]**.
"The ring is closed, so its last vertex is dropped." must not become
"The ring is closed. So its last vertex is dropped."
Either keep it as one sentence, or rewrite the second half so it stands on its own:
"As the ring is closed, its last vertex is dropped." or "Its last vertex is therefore dropped."

#### Use :, and ; sparingly

See the rule above: these could most of the time be separate sentences **[Y4, weight 1]**.

#### Plain ASCII punctuation

Write `...` for an ellipsis and `--` for a dash **[Y5, weight 1]**.

## Checklist

Ask of every comment:

1. Does the first sentence say what the function does, without starting from an argument name? **[S1]**
2. Within each paragraph, bullet point, or section, does every sentence follow from the one before it, or is it a list? **[S2]**
3. Is there a line that only defines a term? Fold it into the sentence that uses the term. **[S3]**
4. Is there a line that stands alone but is really a consequence of another? Connect them. **[S4]**
5. For every argument mentioned: would a reader who has not seen the body know what it does? **[S7]**
6. Does a sentence lead with "If `x=...`," or "With `x`," for a non-default case? **[S5]**
7. Does a sentence use "otherwise", or chain several clauses with commas? Split it. **[S6]**
8. Are the sentences ordered as what it does, surprises, then preconditions? **[S9]**
9. Does a sentence start with "So", "And", "But", "Or", or "Which"? **[Y1]**
10. Would a human engineer write every sentence in a code comment? **[S8]**
11. Then the [Spelling](#spelling) and [Style](#style) rules (Y2 to Y9).
