---
name: pr-text
description: "Write a short prose PR text for this branch into a file in /tmp."
disable-model-invocation: true
---

Write the PR text for the branch in the checkout: a title and a few paragraphs of prose
that a reviewer reads in one go.
Paths below are relative to this skill's base directory.

## Steps

1. **Find the scope.** Run `python3 ../rules-pass-single/scripts/fork_point.py`. It prints `<sha> <branch>`.
   Take its pick even when it warns. The PR is the commits in `<sha>..HEAD`.
   Done when you have the repository name, the current branch, the fork point and the commit count.

2. **Read the change.** Read the commit messages and the full diff `<sha>..HEAD`,
   plus the surrounding code wherever the diff alone does not explain the mechanism.
   Note any issue number the branch name or commits mention, any tests the diff adds,
   and any change that breaks existing callers of a public API.
   When neither the commits nor the code reveal why the change was made, ask the user.
   Done when you can say in one sentence each why the change was made and how the code now achieves it.

3. **Write the text** to `/tmp/pr-<repo>-<branch>.md` (slashes in the branch become `-`), overwriting it:

   ```
   Repository: <repo>
   Branch: <branch>
   Fork point: <base branch> @ <short sha>
   Commits: <count>

   <title>

   ---

   Closes #<n>

   <body>

   **Breaking:** <what callers must change>
   ```

   - **Title**: follow the convention of the recent `git log` on the base branch (e.g. `feat(x):` prefixes),
     or else write a plain imperative sentence.
   - **Closes** line only when step 2 found an issue number; **Breaking** paragraph only for a breaking API change.
   - **Body**: one or two short paragraphs, the why first, then the how.
     When the diff adds tests, one sentence says they cover the new behaviour.
     Name behaviour in natural language and keep identifiers to the few a reviewer needs to find the code.
     Stay under ~8 sentences unless the PR is genuinely large.
   - Apply every rule of `../rules-pass-single/references/write-like-human.md`, with two overrides for GitHub:
     the body is paragraphs only (where those rules allow bullets or sections),
     and each paragraph sits on one line, because GitHub renders every newline in a PR body as a line break.

   Done when every sentence of the body passes the checklist in `write-like-human.md`.

4. **Show it.** If you have the `open-in-zathura` tool, open the file with it.
   Reply with the file path only.
   If `git status --porcelain` shows uncommitted changes, add one line saying they are not in the text.
