---
name: findings-to-todo
description: Findings from a review or audit (ponytail-review, ponytail-audit, code-review) → mirror them into the todo list. Only in harnesses with a todo tool, like pi.dev.
---

After writing the report, create one task per actionable finding in one batch call:
- subject: the report's number, then the title: `2. Fix order day in close_day`
- description: `file:line` and the fix
- metadata: the report's group, e.g. `{ "group": "Must fix" }`

Verdict, summary and no-action items stay in the report only.
Done when every actionable finding has a task; fixing waits for the user.
Todo ids differ from report numbers: for "fix 2 and 5", match the number in the subject.
