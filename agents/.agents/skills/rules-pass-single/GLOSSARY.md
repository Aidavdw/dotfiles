# Rules pass

Checking text in a repo against written rulesets, with the judging done by editor subagents and the fixes written back into the files.
Shared by every skill that runs or reuses a rules pass.

## Language

### Input

**Ruleset**:
A written set of rules, with an ID per rule, that judges one kind of text: comments or prose.
_Avoid_: rules file, pass (when you mean the ruleset)

**Scope**:
The files, directories, or git range a run covers. By default, the changes since the **Fork point**.

**Fork point**:
The commit where the current branch left its **Parent branch**.
_Avoid_: merge base (when you mean this one in particular)

**Parent branch**:
The branch the current branch was started from, which can be a sibling feature branch rather than the default branch.

### State

**State file**:
The single record of a run: every **Entry**, with every **Verdict** appended to it in order.

**Entry**:
One piece of text from a file, such as a comment (one paragraph of it, for a long one) or a Markdown paragraph, along with its **Verdicts**.
_Avoid_: item (which is the code a comment documents), comment (an entry can be prose)

**Original**:
The text of an **Entry** as it was in the file when the run started.

**Latest text**:
The text that the last **Suggestion** of an **Entry** proposes, or else its **Original**. It is empty after a **Deletion**.

### Judging

**Editor**:
A fresh subagent that judges **Entries** against one or more **Rulesets** and appends its **Verdicts** to the **State file**.
_Avoid_: worker, reviewer

**File group**:
The files handed to one **Editor** in a **Round**. No other **Editor** works on them in that **Round**.

**Round**:
One go through every pending **Entry**, by every **Ruleset** of the run.

**Verdict**:
What a **Ruleset** decides about the **Latest text** of an **Entry**: an **Approval**, a **Suggestion**, a **Deletion**, or a **Rename**.

**Approval**:
A **Verdict** saying the **Latest text** breaks none of a **Ruleset**'s rules.
_Avoid_: OK (except as the marker)

**Suggestion**:
A **Verdict** that proposes a complete new text. Its own **Ruleset** and every later one in the run still have to approve it.
_Avoid_: rewrite, fix

**Cut**:
A **Suggestion** that only removes facts or sentences, with a rule ID that says why.

**Deletion**:
A final **Verdict** that removes the whole **Entry** from the file.

**Rename**:
A final **Verdict** that renames the item a comment documents, instead of keeping the comment.

**Codes line**:
The rule IDs that the **Latest text** breaks, after the name of the **Ruleset** that found them, written in front of a **Suggestion**, **Deletion**, or **Rename**.

**Move**:
A fact that one **Entry** hands to another, where it belongs, and drops from its own text.

**Manual**:
The state of an **Entry** that did not converge after too many **Suggestions**. The person running the pass settles it.
_Avoid_: unresolved, failed

### Output

**Write-back**:
Writing the final **Latest text** of every finished **Entry** into its file, which happens once at the end of a run.
