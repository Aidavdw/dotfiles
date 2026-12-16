#!/usr/bin/env python3
"""End-to-end check of the scripts on a throwaway git repo: python3 test_scripts.py"""

import ast
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from next_round import groups  # noqa: E402
from state import Entry, locked, pending_rulesets  # noqa: E402

N, D, S = "comment-necessity", "comment-duplication", "comment-style"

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


def g():
    """Returns two."""
    return 2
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

SPLIT_RS = """\
/// Summary line.
///
/// Second paragraph,
/// two lines.
///
/// ```
/// let a = 1;
///
/// let b = 2;
/// ```
///
/// Last paragraph.
pub fn g() {}
// One.
//
// Two.
fn x() {}
"""

SPLIT_PY = '''\
def h():
    """Summary.

    Middle paragraph.

    Last paragraph.
    """
    return 1


def k():
    """One.

    Two.

    Three.
    """
'''


def run(script: str, *args: str, ok: bool = True, stdin: str = "") -> str:
    result = subprocess.run([sys.executable, HERE / script, *args], capture_output=True, text=True, input=stdin)
    assert (result.returncode == 0) == ok, (script, result.stdout, result.stderr)
    return result.stdout + result.stderr


def append(state: str, where: str, *lines: str) -> None:
    text = Path(state).read_text().split("\n## ")
    i = next(i for i, part in enumerate(text) if part.lstrip("# ").startswith(where + "\n"))
    text[i] = text[i].rstrip("\n") + "\n" + "\n".join(lines) + "\n"
    Path(state).write_text("\n## ".join(text))


def git(*args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", *args], check=True, capture_output=True)


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = os.path.realpath(tmp)
        os.environ["XDG_CACHE_HOME"] = tmp  # the state files go here too, so none are left behind
        os.mkdir(f"{tmp}/repo")  # outside it, so collect_git does not pick up the state files
        os.chdir(f"{tmp}/repo")
        check(tmp)
        os.mkdir(f"{tmp}/fork")
        os.chdir(f"{tmp}/fork")
        check_fork_point()
    print("ok")


def check_fork_point() -> None:
    # add_parts forked off f2, which forked off main: f2 wins, with a warning that names main.
    git("init", "-q", "-b", "main")
    git("commit", "-q", "--allow-empty", "-m", "init")
    git("checkout", "-q", "-b", "f2")
    Path("a.rs").write_text(RUST)
    git("add", "a.rs")
    git("commit", "-q", "-m", "shared")
    git("checkout", "-q", "-b", "add_parts")
    git("commit", "-q", "--allow-empty", "-m", "own")
    out = run("fork_point.py")
    assert " f2\n" in out and "warning: f2 is not the default branch; main forks at" in out, out
    out = run("collect_git.py", "--text", "comments", "--fork-point")
    assert "\n0 entries\n" in out and "Against main there are 2 entries" in out, out
    git("checkout", "-q", "main")
    assert "warning" not in run("fork_point.py", ok=False)  # main has no parent at all


def check(tmp: str) -> None:
    # Files are packed whole into groups of about 10 entries, and into 6 groups at most.
    assert groups({"a": 3, "b": 8, "c": 1, "d": 10}) == [["a", "b"], ["c", "d"]]
    assert len(groups({str(i): 5 for i in range(14)})) == 5

    # A [DEL] empties the text, so a fact moved in later does not bring it back. A SAFETY [DEL] is refused.
    assert Entry("x", 1, ["// a", "G2", "// b", "[OK:r]", "G2", "[DEL]", '[MOVEDFROM:y:1 "f"]']).current == []
    assert Entry("x", 1, ["// a", "G2", "// b", "[OK:r]", "G2", "// c"]).approved == ["// b"]
    assert Entry("x", 1, ["// SAFETY: a", "G2", "[DEL]"]).current == ["// SAFETY: a"]
    # A suggestion voids the approvals of its own ruleset and the later ones, not the earlier ones.
    order = [N, D, S]
    assert Entry("x", 1, ["// a", f"[OK:{N}]", f"[OK:{D}]"]).is_done(N, order)
    changed = Entry("x", 1, ["// a", f"[OK:{N}]", f"[OK:{S}]", f"{D}: C3", "// b", f"[OK:{S}]"])
    assert pending_rulesets(changed, order) == [D]
    restyled = Entry("x", 1, ["// a", f"[OK:{N}]", f"[OK:{D}]", f"{S}: S1 (total 2 -> x: y)", "// b"])
    assert pending_rulesets(restyled, order) == [S]
    # A suggestion by no known ruleset, or a moved-in fact, voids every approval.
    assert pending_rulesets(Entry("x", 1, ["// a", f"[OK:{N}]", f"[OK:{S}]", "G2", "// b"]), order) == order
    assert not Entry("x", 1, ["// a", f"[OK:{N}]", '[MOVEDFROM:y:1 "f"]']).is_done(N, order)

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "init")
    Path("a.rs").write_text(RUST)
    Path("b.py").write_text(PY)
    Path("doc.md").write_text(DOC)

    state = run("collect_git.py", "--text", "comments", "HEAD").splitlines()[0]
    assert state.startswith(f"{tmp}/rules-pass/{tmp.lstrip('/')}/repo/"), state
    headers = [l for l in Path(state).read_text().splitlines() if l.startswith("## ")]
    assert headers == ["## a.rs:1", "## a.rs:4", "## b.py:6", "## b.py:10", "## b.py:15"], headers

    # A line scope picks the text on it, or the doc comment of the item declared on it.
    for scope, expected in [("b.py:14", ["## b.py:15"]), ("a.rs:2-4", ["## a.rs:1", "## a.rs:4"])]:
        scoped = run("collect_file.py", "--text", "comments", scope).splitlines()[0]
        assert [l for l in Path(scoped).read_text().splitlines() if l.startswith("## ")] == expected, scope

    # Pass 1 (necessity): suggest, delete a SAFETY comment (refused), rename away a sole docstring, delete.
    append(state, "a.rs:1", f"{N}: G2", "/// Adds one to `x`.")
    append(state, "a.rs:4", f"{N}: G2", "[DEL]")
    append(state, "b.py:6", f"{N}: N1", "[RENAME:InvalidInput]")
    append(state, "b.py:10", f"{N}: G2", "[DEL]")
    append(state, "b.py:15", f"{N}: N1", '"""Gives two."""', f"[OK:{N}]")
    assert run("next_round.py", state, N) == "a.rs\n"
    pending = run("pending.py", state, N, "--files", "a.rs", "b.py")
    assert "## a.rs:1" in pending and "## a.rs:4" in pending and "b.py" not in pending, pending
    assert "[DEL]\n[REFUSED:" in pending, pending
    run("write_back.py", state, N, ok=False)

    # a.rs:4 keeps failing, so after 6 suggestions it goes to MANUAL. a.rs:1 is approved.
    append(state, "a.rs:1", f"[OK:{N}]")
    for _ in range(4):
        append(state, "a.rs:4", f"{N}: G2", "[DEL]")
        run("next_round.py", state, N)
    append(state, "a.rs:4", f"{N}: G2", "[DEL]")
    assert run("next_round.py", state, N) == ""
    assert Path(state).read_text().count("[MANUAL]") == 1

    # Duplication moves text from a.rs:1 to an empty spot above line 8.
    assert "## a.rs:1" in run("pending.py", state, N, D, "--files", "a.rs")
    append(state, "a.rs:1", f"{D}: C5", '[MOVETO:a.rs:8 "Uses addition."]', "[DEL]")
    assert run("next_round.py", state, N, D) == "b.py a.rs\n"  # a.rs:8 is new, at the end
    assert "(linked)" in Path(state).read_text()
    assert f"Pending: {N}, {D}\n## a.rs:8" in run("pending.py", state, N, D, "--files", "a.rs")
    append(state, "a.rs:8", f"{D}: C5", "// Uses addition.")
    append(state, "a.rs:8", f"[OK:{D}]")
    append(state, "b.py:15", f"[OK:{D}]")
    pending = run("pending.py", state, N, D, "--files", "a.rs", "b.py")
    assert pending.startswith(f"Pending: {N}\n## a.rs:8") and pending.count("Pending:") == 1, pending

    # Codes of both comment-style and write-like-human score, and an unknown code fails.
    assert run("score.py", "S1", "H5", "P1").startswith("total 5 ->")
    run("score.py", "G1", ok=False)

    # A suggestion that never gets approved is not written: the approved text stays.
    append(state, "b.py:15", "S1", '"""Unapproved."""', "[MANUAL]")

    # The moved-in a.rs:8 was only approved by duplication.
    assert "a.rs:8 waits for comment-necessity" in run("write_back.py", state, N, D, ok=False)
    append(state, "a.rs:8", f"[OK:{N}]")
    out = run("write_back.py", state, N, D)
    assert "b.py:6 [RENAME:InvalidInput] item: class Error(Exception):" in out, out
    assert "written: [DEL] 2, [MANUAL] 2, [OK] rewritten 1, [RENAME] 1\n" in out, out
    assert f"\na.rs:1 [DEL] {N}: G2; {D}: C5\n" in out, out
    rust = Path("a.rs").read_text()
    assert rust.startswith("pub fn add_one"), rust
    assert f"    // FIXME(rules-pass): did not converge, see {state} a.rs:4\n    // SAFETY: nothing unsafe.\n" in rust, rust
    assert "\n// Uses addition.\nlet s" in rust, rust
    py = Path("b.py").read_text()
    assert 'class Error(Exception):\n    ...\n' in py and "# Explains" not in py, py
    assert f'def g():\n    # FIXME(rules-pass): did not converge, see {state} b.py:15\n    """Gives two."""\n' in py, py
    g = next(n for n in ast.parse(py).body if getattr(n, "name", "") == "g")
    assert ast.get_docstring(g) == "Gives two." and py.count("FIXME") == 1, py
    run("write_back.py", state, N, ok=False)  # the originals are gone now

    # Prose: long paragraphs, list items, table rows, and blockquotes, but no comments, code, or headings.
    prose = ["## doc.md:6", "## doc.md:11", "## doc.md:12", "## doc.md:20", "## doc.md:23"]
    state = run("collect_file.py", "--text", "prose", "doc.md").splitlines()[0]
    assert [l for l in Path(state).read_text().splitlines() if l.startswith("## ")] == prose
    git_state = run("collect_git.py", "--text", "prose", "HEAD").splitlines()[0]
    assert [l for l in Path(git_state).read_text().splitlines() if l.startswith("## ")] == prose

    # append.py takes a whole verdict for an existing entry, and nothing else.
    w = "write-like-human"
    run("append.py", state, w, "doc.md:6", stdin="H1\n", ok=False)
    run("append.py", state, w, "doc.md:6", stdin="Some text.\n", ok=False)
    run("append.py", state, w, "doc.md:6", stdin=f"[OK:{S}]\n", ok=False)
    run("append.py", state, w, "doc.md:6", stdin=f"{S}: H1\n[DEL]\n", ok=False)
    run("append.py", state, w, "doc.md:99", stdin=f"[OK:{w}]\n", ok=False)
    run("append.py", state, w, "doc.md:6", stdin=f"H1\nNew text.\n[OK:{w}]\n", ok=False)
    run("append.py", state, w, "doc.md:6", stdin="H1\nNew text.\nH2\nOther text.\n", ok=False)
    run("append.py", state, w, "doc.md:6", stdin="H1\n[DEL]\n")
    assert f"second line.\n{w}: H1\n[DEL]\n" in Path(state).read_text()
    append(state, "doc.md:11", "[OK:write-like-human]")
    append(state, "doc.md:12", "H5", "- A nested item, rewritten with enough words.", "[OK:write-like-human]")
    append(state, "doc.md:20", "[MANUAL]")
    append(state, "doc.md:23", "[MANUAL]")
    out = run("write_back.py", state, "write-like-human")
    assert "manual: doc.md:20" in out, out
    md = Path("doc.md").read_text()
    expected = DOC.replace("This paragraph has more than five words in it,\nand it wraps onto a second line.\n\n", "")
    expected = expected.replace("  - A nested item that also has enough words.", "  - A nested item, rewritten with enough words.")
    expected = expected.replace("> A blockquote with more than five words in it.\n",
                                f"<!-- FIXME(rules-pass): did not converge, see {state} doc.md:23 -->\n"
                                "> A blockquote with more than five words in it.\n")
    assert md == expected, md

    # A comment of 6 lines or more is one entry per paragraph, but not inside a code fence.
    Path("c.rs").write_text(SPLIT_RS)
    Path("d.py").write_text(SPLIT_PY)
    state = run("collect_file.py", "--text", "comments", "c.rs", "d.py").splitlines()[0]
    headers = [l for l in Path(state).read_text().splitlines() if l.startswith("## ")]
    assert headers == ["## c.rs:1", "## c.rs:3", "## c.rs:6", "## c.rs:12", "## c.rs:14",
                       "## d.py:2", "## d.py:4", "## d.py:6", "## d.py:12", "## d.py:14", "## d.py:16"], headers
    # Editors append in parallel, so append.py waits for the lock.
    with locked(state):
        proc = subprocess.Popen([sys.executable, HERE / "append.py", state, S, "c.rs:1"], stdin=subprocess.PIPE,
                                stdout=subprocess.DEVNULL, text=True)
        proc.stdin.write(f"[OK:{S}]\n")
        proc.stdin.close()
        time.sleep(0.5)
        assert proc.poll() is None
    assert proc.wait() == 0
    for where in ["c.rs:6", "c.rs:14", "d.py:2", "d.py:6"]:
        run("append.py", state, S, where, stdin=f"[OK:{S}]\n")
    for where in ["c.rs:3", "c.rs:12", "d.py:4", "d.py:12", "d.py:14", "d.py:16"]:
        run("append.py", state, S, where, stdin="G2\n[DEL]\n")
    # A write-back that breaks a Python file writes nothing.
    broken = run("collect_file.py", "--text", "comments", "d.py:2").splitlines()[0]
    run("append.py", broken, S, "d.py:2", stdin="G2\n[DEL]\n")
    assert "would break" in run("write_back.py", broken, "comment-style", ok=False)
    assert Path("d.py").read_text() == SPLIT_PY

    # Deleting paragraphs leaves no stray separators, and a fully deleted sole docstring leaves a `...`.
    run("write_back.py", state, "comment-style")
    rs = Path("c.rs").read_text()
    assert rs == SPLIT_RS.replace("/// Second paragraph,\n/// two lines.\n///\n", "").replace("///\n/// Last paragraph.\n", ""), rs
    py = Path("d.py").read_text()
    expected = SPLIT_PY.replace("    Middle paragraph.\n\n", "")
    assert py == expected.replace('    """One.\n\n    Two.\n\n    Three.\n    """\n', "    ...\n"), py


if __name__ == "__main__":
    main()
