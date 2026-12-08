#!/usr/bin/env python3
"""End-to-end check of the scripts on a throwaway git repo: python3 test_scripts.py"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent

RUST = """\
/// Adds one.
/// It adds one to x.
pub fn add_one(x: i32) -> i32 {
    // SAFETY: nothing unsafe.
    x + 1
}

let s = "x"; // trailing, not collected
"""

PY = '''\
#!/usr/bin/env python3
import os  # noqa: F401


class Error(Exception):
    """Only a docstring."""


def f():
    # Explains the return.
    return 1
'''

DOC = """\
---
title: front matter with more than five words
---
# A heading that has quite a lot of words

This paragraph has more than five words in it,
and it wraps onto a second line.

Too short to count.

- A list item with more than five words.
  - A nested item that also has enough words.

```text
Code in a fence with plenty of words inside.
```

| Name | Description |
|---|---|
| a | A cell that has more than five words. |
| b | Short cell. |

> A blockquote with more than five words in it.
"""


def run(script: str, *args: str, ok: bool = True) -> str:
    result = subprocess.run([sys.executable, HERE / script, *args], capture_output=True, text=True)
    assert (result.returncode == 0) == ok, (script, result.stdout, result.stderr)
    return result.stdout + result.stderr


def append(state: str, where: str, *lines: str) -> None:
    text = Path(state).read_text().split("\n## ")
    i = next(i for i, part in enumerate(text) if part.lstrip("# ").startswith(where + "\n"))
    text[i] = text[i].rstrip("\n") + "\n" + "\n".join(lines) + "\n"
    Path(state).write_text("\n## ".join(text))


def main() -> None:
    os.chdir(tempfile.mkdtemp())
    subprocess.run(["git", "init", "-q"], check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", "commit", "-q", "--allow-empty", "-m", "init"], check=True)
    Path("a.rs").write_text(RUST)
    Path("b.py").write_text(PY)
    Path("doc.md").write_text(DOC)

    state = run("collect_git.py", "--text", "comments", "HEAD").splitlines()[0]
    headers = [l for l in Path(state).read_text().splitlines() if l.startswith("## ")]
    assert headers == ["## a.rs:1", "## a.rs:4", "## b.py:6", "## b.py:10"], headers

    # Pass 1 (necessity): suggest, delete a SAFETY comment (refused), rename away a sole docstring, delete.
    append(state, "a.rs:1", "G2", "/// Adds one to `x`.")
    append(state, "a.rs:4", "G2", "[DEL]")
    append(state, "b.py:6", "N1", "[RENAME:InvalidInput]")
    append(state, "b.py:10", "G2", "[DEL]")
    pending = run("pending.py", state, "comment-necessity")
    assert "## a.rs:1" in pending and "## a.rs:4" in pending and "b.py" not in pending, pending
    run("write_back.py", state, ok=False)

    # Passes 2 and 3 on a.rs:4 keep failing, so it goes to MANUAL. a.rs:1 is approved.
    append(state, "a.rs:1", "[OK:comment-necessity]")
    append(state, "a.rs:4", "G2", "[DEL]")
    run("pending.py", state, "comment-necessity")
    append(state, "a.rs:4", "G2", "[DEL]")
    assert run("pending.py", state, "comment-necessity") == ""
    assert Path(state).read_text().count("[MANUAL]") == 1

    # Duplication moves text from a.rs:1 to an empty spot above line 8.
    assert "## a.rs:1" in run("pending.py", state, "comment-duplication")
    append(state, "a.rs:1", "C5", '[MOVETO:a.rs:8 "Uses addition."]', "[DEL]")
    assert "1 moves linked" in run("link_moves.py", state)
    assert "## a.rs:8" in run("pending.py", state, "comment-duplication")
    append(state, "a.rs:8", "C5", "// Uses addition.")
    append(state, "a.rs:8", "[OK:comment-duplication]")
    assert run("pending.py", state, "comment-duplication") == ""

    # Codes of both comment-style and write-like-human score, and an unknown code fails.
    assert run("score.py", "S1", "H5", "P1").startswith("total 5 ->")
    run("score.py", "G1", ok=False)


    out = run("write_back.py", state)
    assert "b.py:6 [RENAME:InvalidInput] item: class Error(Exception):" in out, out
    rust = Path("a.rs").read_text()
    assert rust.startswith("pub fn add_one"), rust
    assert "    // FIXME: rewrite comment\n    // // SAFETY: nothing unsafe.\n" in rust, rust
    assert "\n// Uses addition.\nlet s" in rust, rust
    py = Path("b.py").read_text()
    assert 'class Error(Exception):\n    ...\n' in py and "# Explains" not in py, py
    run("write_back.py", state, ok=False)  # the originals are gone now

    # Prose: long paragraphs, list items, table rows, and blockquotes, but no comments, code, or headings.
    prose = ["## doc.md:6", "## doc.md:11", "## doc.md:12", "## doc.md:20", "## doc.md:23"]
    state = run("collect_file.py", "--text", "prose", "doc.md").splitlines()[0]
    assert [l for l in Path(state).read_text().splitlines() if l.startswith("## ")] == prose
    git_state = run("collect_git.py", "--text", "prose", "HEAD").splitlines()[0]
    assert [l for l in Path(git_state).read_text().splitlines() if l.startswith("## ")] == prose

    append(state, "doc.md:6", "[OK:write-like-human]")
    append(state, "doc.md:11", "[OK:write-like-human]")
    append(state, "doc.md:12", "H5", "- A nested item, rewritten with enough words.", "[OK:write-like-human]")
    append(state, "doc.md:20", "[MANUAL]")
    append(state, "doc.md:23", "[MANUAL]")
    out = run("write_back.py", state)
    assert "manual: doc.md:20" in out, out
    md = Path("doc.md").read_text()
    expected = DOC.replace("  - A nested item that also has enough words.", "  - A nested item, rewritten with enough words.")
    expected = expected.replace("> A blockquote with more than five words in it.\n",
                                "<!-- FIXME: rewrite\n> A blockquote with more than five words in it.\n[MANUAL]\n-->\n")
    assert md == expected, md
    print("ok")


if __name__ == "__main__":
    main()
