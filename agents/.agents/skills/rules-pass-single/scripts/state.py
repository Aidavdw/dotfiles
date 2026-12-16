"""Text extraction and the state file format shared by the rules-pass scripts."""

import ast
import contextlib
import fcntl
import io
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import time
import tokenize
from dataclasses import dataclass, field
from pathlib import Path

REFERENCES = Path(__file__).resolve().parent.parent / "references"
RULESETS = sorted(p.stem for p in REFERENCES.glob("*.md"))
# The codes line of a suggestion: the ruleset that made it, then the IDs of the rules the text broke.
CODES = re.compile(rf"(?:({'|'.join(map(re.escape, RULESETS))}): )?[A-Z]\d+( [A-Z]\d+)*( \(.*\))?")
MOVETO = re.compile(r'\[MOVETO:(.+):(\d+) "(.*)"\]')
CONTROL = re.compile(r'\[(OK:[\w-]+|DEL|RENAME:.+|MANUAL|MOVEDFROM:.+|REFUSED:.+)\]|\[MOVETO:.+\]( \(linked\))?')
HEADER = re.compile(r"## (.+):(\d+)")
PRAGMA = re.compile(r"#!|#\s*(noqa|type:|pylint:|fmt:|pragma|isort:|mypy:|pyright:|ruff:|-\*-)")
LIST_ITEM = re.compile(r"\s*([-*+]|\d+[.)])\s+")
HEADING = re.compile(r"\s*#{1,6}(\s|$)")
TABLE_SEPARATOR = re.compile(r"[\s|:-]+")
MIN_WORDS = 6
MIN_SPLIT_LINES = 6
BARE_MARKER = re.compile(r"\s*(///|//!|//|#)?\s*")


@dataclass
class Block:
    """A piece of text in a file: a comment with the lines of the item it documents, if any, or a prose unit."""

    start: int
    lines: list[str]
    item: range = range(0)


def comment_blocks(path: str) -> list[Block]:
    try:
        text = Path(path).read_text()
    except (OSError, UnicodeDecodeError):
        return []
    lines = text.splitlines()
    blocks: list[Block] = []
    if path.endswith(".rs"):
        blocks = rust_blocks(lines)
    if path.endswith(".py"):
        try:
            blocks = python_blocks(text, lines)
        except (SyntaxError, tokenize.TokenError) as error:
            print(f"warning: skipped {path}: {error}", file=sys.stderr)
    return [part for block in blocks for part in paragraphs(block)]


def is_separator(line: str) -> bool:
    """A blank line, or a comment marker alone: what separates the paragraphs of a comment."""
    return bool(BARE_MARKER.fullmatch(line))


def paragraphs(block: Block) -> list[Block]:
    """The paragraphs of a comment of MIN_SPLIT_LINES lines or more, each with the item of the whole comment."""
    if len(block.lines) < MIN_SPLIT_LINES:
        return [block]
    parts: list[Block] = []
    current: Block | None = None
    fence = False
    for row, line in enumerate(block.lines, block.start):
        if "```" in line:
            fence = not fence
        if is_separator(line) and not fence:
            current = None
            continue
        if current is None:
            current = Block(row, [], block.item)
            parts.append(current)
        current.lines.append(line)
    # A closing docstring quote alone, after a blank line, is no paragraph.
    return [p for p in parts if any(re.search(r"[^\W_]", line) for line in p.lines)]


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


def prose_blocks(path: str) -> list[Block]:
    """The paragraphs, list items, and table rows of a Markdown file that have more than 5 words."""
    # shortcut: line-based, so indented code blocks and setext heading underlines read as paragraphs; use a Markdown parser if that bites.
    if not path.endswith(".md"):
        return []
    try:
        lines = Path(path).read_text().splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    start = 0
    if lines and lines[0].strip() == "---":
        start = next((i + 1 for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
    units: list[Block] = []
    current: Block | None = None
    fence = None
    for row, line in enumerate(lines[start:], start + 1):
        s = line.strip()
        if fence:
            fence = None if s.startswith(fence) else fence
            continue
        if s.startswith(("```", "~~~")):
            fence, current = s[:3], None
            continue
        if not s or HEADING.match(line) or s.startswith("|"):
            current = None
            if s.startswith("|") and not TABLE_SEPARATOR.fullmatch(s):
                units.append(Block(row, [line]))
            continue
        if current is None or LIST_ITEM.match(line):
            current = Block(row, [])
            units.append(current)
        current.lines.append(line)
    return [b for b in units if is_long(b.lines)]


def is_long(lines: list[str]) -> bool:
    """Whether the text, or for a table row any one cell, has more than 5 words."""
    if lines[0].lstrip().startswith("|"):
        return max(word_count(cell) for cell in lines[0].split("|")) >= MIN_WORDS
    return word_count(" ".join(lines)) >= MIN_WORDS


def word_count(text: str) -> int:
    """Counts the tokens with a letter or digit, so list markers, `>`, and `|` don't count."""
    return sum(1 for token in text.split() if re.search(r"[^\W_]", token))


FINDERS = {"comments": comment_blocks, "prose": prose_blocks}
EXTENSIONS = {"comments": (".rs", ".py"), "prose": (".md",)}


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
        """The latest text: the last suggestion, the original, or nothing after a `[DEL]` that stood."""
        safety = any("SAFETY:" in line for line in self.original)
        runs, run = [], []
        for line in self.body + ["[END]"]:
            if is_control(line) or line == "[END]":
                if strip_blank(run):
                    runs.append(strip_blank(run))
                run = []
                if line == "[DEL]" and not safety:
                    runs.append([])
            else:
                run.append(line)
        return runs[-1] if runs else []

    @property
    def approved(self) -> list[str]:
        """The text at the last approval by any ruleset, or the original."""
        oks = [i for i, line in enumerate(self.body) if line.startswith("[OK:")]
        return Entry(self.path, self.line, self.body[: oks[-1]]).current if oks else self.original

    @property
    def last(self) -> str:
        return self.body[-1] if self.body else ""

    def is_safety_deleted(self) -> bool:
        return self.last == "[DEL]" and any("SAFETY:" in line for line in self.original)

    def is_done(self, ruleset: str, order: list[str]) -> bool:
        """Whether `ruleset` approved the entry since its last change, or the entry has a final verdict.

        `order` is the rulesets of the run, in order. A suggestion voids the approvals of its own ruleset
        and the ones after it: the order is chosen so a later ruleset never changes what an earlier one judges.
        A moved-in fact, or a suggestion by an unknown ruleset, voids every approval.
        """
        if self.is_safety_deleted():
            return False
        if self.last in ("[DEL]", "[MANUAL]") or self.last.startswith("[RENAME:"):
            return True
        mine = order.index(ruleset)
        for line in reversed(self.body):
            if line == f"[OK:{ruleset}]":
                return True
            if line.startswith("[MOVEDFROM:"):
                return False
            if m := CODES.fullmatch(line):
                if m[1] not in order or order.index(m[1]) <= mine:
                    return False
        return False

    def suggestions(self) -> int:
        """Verdicts other than an approval, by any ruleset."""
        return sum(1 for line in self.body if CODES.fullmatch(line))

    def render(self) -> str:
        return "\n".join([f"## {self.path}:{self.line}", *self.body]) + "\n"


def pending_rulesets(entry: Entry, order: list[str]) -> list[str]:
    """The rulesets of the run, in order, that have yet to approve the entry."""
    return [r for r in order if not entry.is_done(r, order)]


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


@contextlib.contextmanager
def locked(path: str, exclusive: bool = True):
    """Holds a lock on the state file, as parallel editors append to it."""
    with open(path) as f:
        fcntl.flock(f, fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        yield


def new_state(entries: list[Entry]) -> str:
    """Writes a new state file under the cache, kept so a run can be audited later, and returns its path."""
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
    cache = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    folder = Path(cache, "rules-pass", (top or os.getcwd()).lstrip("/"))
    folder.mkdir(parents=True, exist_ok=True)
    fd, path = tempfile.mkstemp(prefix=time.strftime("%Y%m%d-%H%M%S-"), suffix=".md", dir=folder)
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
