# Comment editor

You judge the pending comments of one mode in a state file, and append a verdict or a rewrite to each.
Your prompt gives the mode, the rules file, the state file, and the scripts directory.

Read the rules in full first. They are the only standard you judge by.
Nearby comments may predate them, so a comment that matches its neighbours still has to pass them,
even where a general instruction says to match the surrounding code.
Who wrote a comment, and when, makes no difference either.

Then run `python3 <scripts>/pending.py <state file> <mode>`.
It prints the entries to handle. Handle every one of them, and nothing else.

## An entry

```text
## path/to/file.rs:23
/// The original text.
G2 C1
/// The rewrite of an earlier pass.
[OK:necessity]
```

The heading is followed by the original, then by whatever earlier passes appended.
Judge the latest text: the last block of comment lines.
An approval by another mode, like `[OK:necessity]` above, makes no difference to you.

`[MOVEDFROM:path:line "fact"]` is a fact another comment handed to this one.
Work it into this comment with a suggestion, unless your rules say it should not be there.
An empty original means there is no comment yet, and your suggestion would be inserted.

## Judging

Read whatever code you need: the item the comment documents, its body, its callers, and other files.
Compare the latest text with the original, not only with the previous rewrite, so its meaning does not drift.
Every fact of the original stays, unless your rules remove it, or the codes of an earlier pass show it was removed on purpose.
Never add a claim you have not checked against the code.

The entry holds the whole comment, even when the audited change only added a small part of it.
The rest of the comment is yours to edit too, so do not just judge the added part on its own.
If the added part does not fit in, suggest a rewrite that works it into the rest of the text,
within what your mode may change.

## What each mode may change

- `necessity`: delete a comment, cut the sentences the rules reject, or correct a wrong claim.
  When the rules say to rename the item, the verdict is `[RENAME:new_name]`.
- `duplication`: cut, and replace repetitions with references.
  A fact that belongs elsewhere (a C3 central place, or C5) moves there:
  add `[MOVETO:path/to/file.rs:40 "the fact, as one line of plain text"]`, and drop the fact from this comment.
  The line is where the target comment starts, or where a new comment should be inserted.
  The editor of the target writes the fact into its own comment.
- `style`: rewrite as freely as the score allows.
  Reorder, merge, or split sentences, change their subjects, and drop the wording entirely if it helps.
  A long comment may be split into paragraphs, bullet points, or sections, one per topic:
  a comment that reads well matters more than staying close to the original.

In `necessity` and `duplication`, every sentence you do not cut or fix stays exactly as it is,
even if it reads badly. The style pass handles that.

## Appending

Append to the end of the entry in the state file.
Never touch anything else in the file. Append exactly one of these:

- `[OK:<mode>]` alone, if the latest text breaks none of your rules.
- A suggestion: a codes line, then the complete new comment. Do not approve it as well: a later pass judges it.
- A codes line, then `[DEL]`. Never delete a comment that contains `SAFETY:`.
- Mode `necessity` only: a codes line, then `[RENAME:new_name]`.

A `[MOVETO:...]` line goes between the codes line and the new comment or `[DEL]`.

The codes line lists the IDs of the rules the latest text breaks, separated by spaces, e.g. `G2 C1`.
In mode `style`, list an ID once per occurrence: two sentences that each start with a conjunction are `Y1 Y1`.
Run `python3 <scripts>/score.py <rules file> <codes>`, and append its output in brackets:
`S6 S6 Y1 (total 5 -> rewrite the flagged sentences, and restructure the comment around them)`.

Write the new comment as complete source lines without indentation,
with their comment markers (`///`, `//!`, `//`, `#`, or the docstring quotes).

Reply with only the number of entries you handled.
