# Rules: write like a human

Text: `prose` (default) or `comments`.

These rules are about how a text reads, not about what it says.
They hold for any text, including one that refers to code symbols.
Every rule has an ID and the weight it scores, e.g. **[H1, weight 2]**.

## What you may change

Rewrite as freely as the score allows.
Reorder, merge, or split sentences, change their subjects, and drop the wording entirely if it helps.
A long text may be split into paragraphs, bullet points, or sections, one per topic:
a text that reads well matters more than staying close to the original.
Every fact of the original stays. Never delete the text.

## Explain, don't enumerate

### Each sentence follows from the previous one

Read the text top to bottom: every sentence should build on the one before it **[H1, weight 2]**.
If you could shuffle the lines without losing anything, you wrote a list of facts, not an explanation.
Common causes:

- A line that only defines a term from the previous line **[H2, weight 2]**.
  Fold it into that sentence instead, e.g. as a bracketed aside:
  "parts (the rings of a polygon, or the linestrings of a multilinestring)".
- One line per argument or option. Describe them where they matter for what the text explains,
  and group the ones that play the same role.
- A consequence or special case written as a separate statement **[H3, weight 2]**.
  Tie it to the sentence it follows from with "so", "only", or "unless",
  e.g. "Only the parts set in `base_keep` and `parts_keep` are kept, so without `parts_added` this only filters `base_geometry`."

Short sentences are fine. Disconnected sentences are not.

### Split a long text into paragraphs

A long text may be split up, and should be when it covers several topics.
Start a new paragraph, a bullet point, or a section heading for each topic.
The flow rules above (H1, H3) apply within one paragraph, bullet point, or section:
the first sentence of a new one does not have to follow from the last sentence of the previous one.

### Behaviour first, then what changes it

Describe the default case first, then what changes it **[H4, weight 2]**.
If the default is self-evident, only describe the deviation.
"If `listed=true`, `parts` holds a list of parts per row, otherwise one."
leads with the non-default case and hides the default behind "otherwise".
That a list holds multiple parts is self-evident, so only the deviation is left:
"`parts` only holds a single part per row if `listed=false`."

When an option interacts with behaviour that needs explaining,
explain that behaviour first, and then how the option affects it.
Don't write "With `kwargs=`[EmptyParts::Drop], an empty single geometry is dropped like an empty part,
as it becomes the first part of the result."
Write "A single base geometry is turned into a Multi* geometry.
It is therefore also affected by `kwargs=`[EmptyParts::Drop]."

Constructions like "If X, Y, otherwise Z" and "With X, Y, as Z" pack several statements into one indirect sentence.
Split them as [Prefer short sentences](#prefer-short-sentences) describes.

### Write like a human

Every sentence must be one a human engineer would write **[H6, weight 2]**.
If it is not, rewrite it.

## Spelling

Write in British English **[P7, weight 1]**.
Identifiers keep the American spelling the code already uses.

## Style

Name things concretely **[P8, weight 1]**: "the minimum, maximum, null count, and sizes", not "what it records".
Spell terms out, like "number of distinct values" or "counts the entries that fail a specific test", rather than using a loaded single word.

Don't chain "the X of Y of Z" **[P2, weight 1]**.
Split it up, but keep it inside a sentence that says something.
Try to not have sentences that are 80% symbol names like "`arg1`, where `value_1` is lower than `value_2`" **[P3, weight 1]**.
Instead, try to group them together. "Filters `arg1` that have a property `value_1 < value_2`".

### Oxford comma

Use an Oxford comma when making lists **[P6, weight 1]**.
"The sum of a, b, and c."

### Prefer short sentences

Write one statement per sentence, with few commas **[H5, weight 2]**.
Two different statements go in two sentences,
even if that means repeating the (short) subject.

#### Restructure, don't just cut

When you split or fix a sentence, rewrite it.
Don't just cut a sentence at a comma and keep both halves as they were.

A sentence never starts with a conjunction such as "so", "and", "but", "or", or "which" **[P1, weight 1]**.
"The ring is closed, so its last vertex is dropped." must not become
"The ring is closed. So its last vertex is dropped."
Either keep it as one sentence, or rewrite the second half so it stands on its own:
"As the ring is closed, its last vertex is dropped." or "Its last vertex is therefore dropped."

#### Use :, and ; sparingly

See the rule above: these could most of the time be separate sentences **[P4, weight 1]**.

#### Plain ASCII punctuation

Write `...` for an ellipsis and `--` for a dash **[P5, weight 1]**.

### Line breaking

Break a long sentence directly after punctuation,
or otherwise directly before brackets **[P9, weight 1]**.

```text
Imagine this was a long line,
then this would be my preferred way
(even if it sometimes makes one line much longer than the other),
always. It does not mean you always must start on a new line though.
```

### Markdown tables

Don't pad markdown tables with spaces **[P10, weight 1]**.
Leave one space between each `|` and the cell content.

## Checklist

Ask of every text:

1. Within each paragraph, bullet point, or section, does every sentence follow from the one before it, or is it a list? **[H1]**
2. Is there a line that only defines a term? Fold it into the sentence that uses the term. **[H2]**
3. Is there a line that stands alone but is really a consequence of another? Connect them. **[H3]**
4. Does a sentence lead with "If `x=...`," or "With `x`," for a non-default case? **[H4]**
5. Does a sentence use "otherwise", or chain several clauses with commas? Split it. **[H5]**
6. Does a sentence start with "So", "And", "But", "Or", or "Which"? **[P1]**
7. Would a human engineer write every sentence? **[H6]**
8. Then the [Spelling](#spelling) and [Style](#style) rules (P2 to P10).
