---
name: uv-offline
description: "`uv` commands in the sandbox, including `uv test`: run them offline."
---

The sandbox has no network, so uv fails whenever it reaches for the package index.
Prefix every `uv` command with `UV_OFFLINE=1` so uv resolves from its local cache: `UV_OFFLINE=1 uv run pytest`.

When a package is missing from the cache, stop and tell the user which one.
