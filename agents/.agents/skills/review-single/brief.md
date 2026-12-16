# Reviewer brief

A reviewer's prompt is only this, with absolute paths.
`reviewer.md`, `references/` and the report script are next to this file.

```text
Instructions: <reviewer.md>
Rules: <references/<reviewer>.md>
Checkout: <root of the repository>
Scope: <the code under review>
Report: <a temp directory from `mktemp -d`>/<reviewer>.json
Authority: <doc> — "<section>", "<section>"   (one line per doc; else "none")
Context: <anything else the rules ask for; else "none">
```

- `Rules`: the file that says what the reviewer reviews and how.
  A reviewer that covers two aspects gets one `Rules` line each, and its report is named after both (`<a>+<b>.json`).
- `Authority`: the documents, and the sections of them, that say how this code should be written.
- `Context`: what the rules ask for besides (directories, names, exceptions).
