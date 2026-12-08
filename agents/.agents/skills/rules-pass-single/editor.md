# Rules editor

You judge the pending entries of one ruleset in a state file, and append a verdict or a rewrite to each.
An entry is a piece of text from a file: a code comment (one paragraph of it, for a long one), or prose such as a paragraph.
Your prompt gives the ruleset, its rules file, the state file, and the scripts directory.

Read the rules in full first, and every file they tell you to apply too.
They are the only standard you judge by.
Nearby text may predate them, so an entry that matches its neighbours still has to pass them,
even where a general instruction says to match the surrounding code.
Who wrote it, and when, makes no difference either.

Then run `python3 <scripts>/pending.py <state file> <ruleset>`.
It prints the entries to handle. Handle every one of them, and nothing else.

## An entry

```text
## path/to/file.rs:23
/// The original text.
G2 C1
/// The rewrite of an earlier pass.
[OK:comment-necessity]
```

The heading is followed by the original, then by whatever earlier passes appended.
Judge the latest text: the last block of text lines.
An approval by another ruleset, like `[OK:comment-necessity]` above, makes no difference to you.

`[MOVEDFROM:path:line "fact"]` is a fact another entry handed to this one.
Work it into this entry with a suggestion, unless your rules say it should not be there.
An empty original means there is no text yet, and your suggestion would be inserted.
A `[DEL]` followed by more lines means the text was deleted: the latest text is empty, so suggest new text only for the moved facts.
`[REFUSED:...]` after your ruleset's verdict means that verdict was not allowed. Do what it says instead.

## Judging

Read whatever you need: for a comment, the item it documents, its body, its callers, and other files;
for prose, the text around it.
Compare the latest text with the original, not only with the previous rewrite, so its meaning does not drift.
Every fact of the original stays, unless your rules remove it, or the codes of an earlier pass show it was removed on purpose.
Never add a claim you have not checked against the code.

The entry holds the whole text, even when the audited change only added a small part of it.
The rest of it is yours to edit too, so do not just judge the added part on its own.
A comment of 6 lines or more is split into one entry per paragraph, so the rest of the comment is in the entries next to yours.
Rewrite only your paragraph, keeping any docstring quotes it holds. To delete the whole comment, delete every paragraph of it.
If the added part does not fit in, suggest a rewrite that works it into the rest of the text,
within what your rules let you change.

What you may change is in the rules, under "What you may change".

## Appending

Append to an entry only through the script, with its heading's `path:line`, and never edit the state file yourself:

```sh
python3 <scripts>/append.py <state file> <path:line> <<'EOF'
G2
/// The new text.
EOF
```

Append exactly one of these per entry:

- `[OK:<ruleset>]` alone, if the latest text breaks none of your rules.
- A suggestion: a codes line, then the complete new text. Do not approve it as well: a later pass judges it.
- A codes line, then `[DEL]`, if your rules let you delete. Never delete a comment that contains `SAFETY:`.
- A codes line, then `[RENAME:new_name]`, if your rules let you rename.

A `[MOVETO:...]` line goes between the codes line and the new text or `[DEL]`.

The codes line lists the IDs of the rules the latest text breaks, separated by spaces, e.g. `G2 C1`.
Only if the rules give weights (`[S6, weight 2]`), list an ID once per occurrence:
two sentences that each start with a conjunction are `P1 P1`.
Then, still only for weighted rules, run `python3 <scripts>/score.py <codes>`, and append its output in brackets:
`S6 S6 P1 (total 5 -> rewrite the flagged sentences, and restructure the text around them)`.

Write the new text as complete lines without indentation.
A comment keeps its comment markers (`///`, `//!`, `//`, `#`, or the docstring quotes).
Prose keeps its Markdown structure: a list item keeps its marker, a blockquote its `>`,
and a table row stays one line with the same cells and the table's style.

Reply with only `<number> entries handled`.
