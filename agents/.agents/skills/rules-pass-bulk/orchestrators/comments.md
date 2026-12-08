# Orchestrator: comments

Audits Rust and Python code comments against every comment rule.

- Text: `comments`.
- Rulesets, in order: `comment-necessity`, `comment-duplication`, `comment-style`.
  `comment-style` also applies `write-like-human`, so that needs no pass of its own.
