# Comments and naming

Review whether the comments and names in the scope tell a future reader the truth.
The bar is the comment necessity rules, `../../rules-pass-single/references/comment-necessity.md` relative to this file:
a comment says what the code cannot.
Put a one-line judgment of comment clarity in the fact `"Comments"`, also when it is fine.

## What to check

- A comment that is wrong, stale, or easy to misread.
- A non-obvious mechanism, invariant or choice with no *why*.
- A term used without saying what it means here (e.g. "infallibly").
- A name that says something other than what the thing does.

Phrasing preferences (imperative mood, word choice) are not yours to review.
Each finding's `fix` gives the replacement text.

## Severity

- *should fix*: a wrong or stale comment, a misleading name, and a missing *why* that a reader would get wrong.
- *question*: a term or choice you could not explain from the code.
