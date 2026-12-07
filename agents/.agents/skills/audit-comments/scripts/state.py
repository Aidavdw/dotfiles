"""Comment extraction and the state file format shared by the audit-comments scripts."""

import ast
import io
import os
import re
import sys
import tempfile
import textwrap
import tokenize
from dataclasses import dataclass, field
from pathlib import Path

MODES = ("necessity", "duplication", "style")
CODES = re.compile(r"[A-Z]\d+( [A-Z]\d+)*( \(.*\))?")
VERDICT = re.compile(r"\[(OK:\w+|DEL|RENAME:.+|MANUAL)\]")
MOVETO = re.compile(r'\[MOVETO:(.+):(\d+) "(.*)"\]')
CONTROL = re.compile(r'\[(OK:\w+|DEL|RENAME:.+|MANUAL|MOVEDFROM:.+)\]|\[MOVETO:.+\]( \(linked\))?')
HEADER = re.compile(r"## (.+):(\d+)")
PRAGMA = re.compile(r"#!|#\s*(noqa|type:|pylint:|fmt:|pragma|isort:|mypy:|pyright:|ruff:|-\*-)")


@dataclass
class Block:
    """A comment in a source file, with the lines of the item it documents, if any."""

    start: int
    lines: list[str]
    item: range = range(0)


def comment_blocks(path: str) -> list[Block]:
    try:
        text = Path(path).read_text()
    except (OSError, UnicodeDecodeError):
        return []
    lines = text.splitlines()
    if path.endswith(".rs"):
        return rust_blocks(lines)
    if path.endswith(".py"):
        try:
            return python_blocks(text, lines)
        except (SyntaxError, tokenize.TokenError) as error:
            print(f"warning: skipped {path}: {error}", file=sys.stderr)
    return []


def rust_kind(line: str) -> str | None:
    s = line.lstrip()
    if s.startswith("//!"):
        return "//!"
    if s.startswith("///") and not s.startswith("////"):
        return "///"
    return "//" if s.startswith("//") else None


def rust_blocks(lines: list[str]) -> list[Block]:
    # shortcut: whole-line comments only; a `//` inside a multi-line string counts too, fine for real code.
    blocks: list[Block] = []
    i = 0
    while i < len(lines):
        kind = rust_kind(lines[i])
        if kind is None:
            i += 1
            continue
        j = i
        while j < len(lines) and rust_kind(lines[j]) == kind:
            j += 1
        k = j
        while k < len(lines) and lines[k].lstrip().startswith("#["):
            k += 1
        end = k
        while end < min(k + 20, len(lines)) and not lines[end].rstrip().endswith(("{", ";")):
            end += 1
        blocks.append(Block(i + 1, lines[i:j], range(k + 1, end + 2)))
        i = j
    return blocks


def python_blocks(text: str, lines: list[str]) -> list[Block]:
    blocks: list[Block] = []
    rows: list[int] = []
    for tok in tokenize.generate_tokens(io.StringIO(text).readline):
        if tok.type == tokenize.COMMENT and not tok.line[: tok.start[1]].strip() and not PRAGMA.match(tok.string):
            rows.append(tok.start[0])
    for row in rows:
        if blocks and blocks[-1].start + len(blocks[-1].lines) == row:
            blocks[-1].lines.append(lines[row - 1])
        else:
            blocks.append(Block(row, [lines[row - 1]]))
    for node in ast.walk(ast.parse(text)):
        doc = docstring_node(node)
        if doc and not lines[doc.lineno - 1][: doc.col_offset].strip():
            item = range(node.lineno, doc.lineno) if hasattr(node, "name") else range(0)
            blocks.append(Block(doc.lineno, lines[doc.lineno - 1 : doc.end_lineno], item))
    return sorted(blocks, key=lambda b: b.start)


def docstring_node(node: ast.AST) -> ast.Expr | None:
    if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
        first = node.body[0]
        if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
            return first
    return None


def sole_docstrings(path: str) -> set[int]:
    """Lines of the docstrings that are the only statement of their body, so deleting them needs a `...`."""
    tree = ast.parse(Path(path).read_text())
    return {
        doc.lineno
        for node in ast.walk(tree)
        if (doc := docstring_node(node)) and len(node.body) == 1 and not isinstance(node, ast.Module)
    }


def dedent(lines: list[str]) -> list[str]:
    return textwrap.dedent("\n".join(lines)).splitlines()


def is_control(line: str) -> bool:
    return bool(CODES.fullmatch(line) or CONTROL.fullmatch(line))


@dataclass
class Entry:
    path: str
    line: int
    body: list[str] = field(default_factory=list)

    @property
    def original(self) -> list[str]:
        out = []
        for line in self.body:
            if is_control(line):
                break
            out.append(line)
        return strip_blank(out)

    @property
    def current(self) -> list[str]:
        """The latest text: the last suggestion, or the original."""
        runs, run = [], []
        for line in self.body + ["[END]"]:
            if is_control(line) or line == "[END]":
                if strip_blank(run):
                    runs.append(strip_blank(run))
                run = []
            else:
                run.append(line)
        return runs[-1] if runs else []

    @property
    def last(self) -> str:
        return self.body[-1] if self.body else ""

    def is_safety_deleted(self) -> bool:
        return self.last == "[DEL]" and any("SAFETY:" in line for line in self.original)

    def is_finished(self) -> bool:
        return bool(VERDICT.fullmatch(self.last)) and not self.is_safety_deleted()

    def is_done(self, mode: str) -> bool:
        if self.is_safety_deleted():
            return False
        return self.last in (f"[OK:{mode}]", "[DEL]", "[MANUAL]") or self.last.startswith("[RENAME:")

    def passes(self, mode: str) -> int:
        """Editor passes in `mode`: they start after the last approval by another mode."""
        start = 0
        for i, line in enumerate(self.body):
            if line.startswith("[OK:") and line != f"[OK:{mode}]":
                start = i + 1
        segment = self.body[start:]
        return sum(1 for line in segment if CODES.fullmatch(line) or line == f"[OK:{mode}]")

    def render(self) -> str:
        return "\n".join([f"## {self.path}:{self.line}", *self.body]) + "\n"


def strip_blank(lines: list[str]) -> list[str]:
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    return lines


def read_state(path: str) -> list[Entry]:
    entries: list[Entry] = []
    for line in Path(path).read_text().splitlines():
        if m := HEADER.fullmatch(line):
            entries.append(Entry(m[1], int(m[2])))
        elif entries:
            entries[-1].body.append(line)
    for entry in entries:
        entry.body = strip_blank(entry.body)
    return entries


def write_state(path: str, entries: list[Entry]) -> None:
    Path(path).write_text("\n".join(e.render() for e in entries))


def new_state(entries: list[Entry]) -> str:
    fd, path = tempfile.mkstemp(prefix="comments-", suffix=".md", dir="/tmp")
    os.close(fd)
    write_state(path, entries)
    return path


def entry_for(path: str, block: Block) -> Entry:
    return Entry(os.path.relpath(path), block.start, dedent(block.lines))


def validate(entries: list[Entry]) -> None:
    """Exits if the state file is malformed, or a source file changed under an original."""
    errors, seen = [], set()
    for e in entries:
        where = f"{e.path}:{e.line}"
        if where in seen:
            errors.append(f"{where}: duplicate entry")
        seen.add(where)
        for line in e.body:
            if re.match(r"\[[A-Z]+[:\]]", line) and not CONTROL.fullmatch(line):
                errors.append(f"{where}: malformed marker {line!r}")
        if not e.original:
            continue
        try:
            source = Path(e.path).read_text().splitlines()[e.line - 1 : e.line - 1 + len(e.original)]
        except OSError as error:
            errors.append(f"{where}: {error}")
            continue
        if [s.strip() for s in source] != [o.strip() for o in e.original]:
            errors.append(f"{where}: the original no longer matches the file")
    if errors:
        sys.exit("invalid state file:\n" + "\n".join(errors))
