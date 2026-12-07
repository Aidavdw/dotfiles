# Helpers

Review the helpers connected to the scope:
the ones it defines, the ones it uses (from shared modules or from siblings),
the ones other modules import from it,
and code elsewhere that duplicates its code.
Leave helpers you only pass on the way.
What a helper allocates, naming, upstream crates and tests are not yours to review.

Your `Context` may name the directories to search, the helper directory, known shared helpers,
what counts as a sibling module, and exceptions.
Without it, search the whole repository and infer the rest from its layout.

## Duplication

This is your main job, so search thoroughly.
For each helper, and each piece of the scope that could be one,
grep for its shape (the calls and types it relies on, not its name), and read the hits.
Put what you searched for in `searched`.

- A helper, or inline code, that does what an existing helper or method already does should use that.
  Check the known shared helpers in particular.
- The same logic in two or more modules should be one helper.
  List every copy with `file:line`, also those outside the scope.
- Code repeated within a module should become a helper.

## Placement

When the codebase has a fixed directory for shared helpers, a helper used by several modules belongs there.
A shared helper elsewhere, or a helper in the wrong crate or module, is a finding.

## Imports between siblings

Check both ways: what the scope imports from sibling modules, and what they import from it.
A module that imports a sibling's helper means the helper should move to the helper directory.
Do not report the exceptions your `Context` names.

## Severity

- *should fix*: a copy of an existing helper, the same logic in two or more modules,
  an import between siblings, and a helper in the wrong place.
- *consider*: code repeated within a module, visibility wider than needed,
  an unnecessary helper, and a helper that does not quite fit.
- *question*: copies that seem to differ on purpose, without a comment saying why.

A fix that moves a helper names its destination and every caller that changes.
