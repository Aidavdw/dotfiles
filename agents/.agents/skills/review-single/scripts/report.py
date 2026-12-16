#!/usr/bin/env python3
"""Validate a review report against ../report.schema.json, or render it as Markdown.

Usage: report.py validate <report.json>
       report.py render <report.json>
       report.py todo <report.json>       the `create` call for pi's `todo` tool, as JSON
       report.py checklist <report.json>  the same list as a Markdown checklist
"""

import json
import re
import sys

SEVERITIES = ["blocker", "should fix", "consider", "question"]
STATUSES = ["passes", "fails", "n/a"]
FINDING_REQUIRED = ["severity", "file", "line", "item", "summary", "rule", "claim", "evidence", "fix"]
FINDING_OPTIONAL = ["id", "contradicts"]
TOP = ["time", "reviewer", "facts", "rules", "findings", "searched", "not_checked"]


# Hand-rolled instead of `jsonschema`, so that a review needs nothing installed.
def errors(report):
    if not isinstance(report, dict):
        return ["the report is not a JSON object"]
    errs = [f"missing field `{k}`" for k in TOP if k not in report]
    errs += [f"unknown field `{k}`" for k in report if k not in TOP + ["orchestrator"]]
    if errs:
        return errs

    for key in ("orchestrator", "time"):
        if not isinstance(report.get(key, ""), str):
            errs.append(f"`{key}` must be a string")
    reviewer = report["reviewer"]
    if not (isinstance(reviewer, str) or (isinstance(reviewer, list) and all(isinstance(r, str) for r in reviewer))):
        errs.append("`reviewer` must be a string or a list of strings")
    if not (isinstance(report["facts"], dict) and all(isinstance(v, str) for v in report["facts"].values())):
        errs.append("`facts` must map names to strings")
    for key in ("searched", "not_checked"):
        if not (isinstance(report[key], list) and all(isinstance(s, str) for s in report[key])):
            errs.append(f"`{key}` must be a list of strings")

    if not isinstance(report["rules"], list):
        errs.append("`rules` must be a list")
    else:
        for i, rule in enumerate(report["rules"]):
            where = f"rules[{i}]"
            if not isinstance(rule, dict) or sorted(rule) != ["rule", "status", "why"]:
                errs.append(f"{where} must have exactly `rule`, `status` and `why`")
            elif rule["status"] not in STATUSES:
                errs.append(f"{where}.status must be one of {STATUSES}")
            elif not (isinstance(rule["rule"], str) and isinstance(rule["why"], str)):
                errs.append(f"{where}: `rule` and `why` must be strings")

    if not isinstance(report["findings"], list):
        return errs + ["`findings` must be a list"]
    for i, f in enumerate(report["findings"]):
        where = f"findings[{i}]"
        if not isinstance(f, dict):
            errs.append(f"{where} must be an object")
            continue
        errs += [f"{where} misses `{k}`" for k in FINDING_REQUIRED if k not in f]
        errs += [f"{where} has unknown field `{k}`" for k in f if k not in FINDING_REQUIRED + FINDING_OPTIONAL]
        if f.get("severity", SEVERITIES[0]) not in SEVERITIES:
            errs.append(f"{where}.severity must be one of {SEVERITIES}")
        line = f.get("line", 1)
        if not isinstance(line, int) or isinstance(line, bool) or line < 1:
            errs.append(f"{where}.line must be a positive integer")
        for k in ["file", "item", "summary", "rule", "claim", "fix", "id"]:
            if k in f and not isinstance(f[k], str):
                errs.append(f"{where}.{k} must be a string")
        if "evidence" in f and not (isinstance(f["evidence"], list) and f["evidence"] and all(isinstance(e, str) for e in f["evidence"])):
            errs.append(f"{where}.evidence must be a non-empty list of strings")
        if "contradicts" in f and not (isinstance(f["contradicts"], list) and all(isinstance(c, str) for c in f["contradicts"])):
            errs.append(f"{where}.contradicts must be a list of ids")

    ids = [f["id"] for f in report["findings"] if isinstance(f, dict) and "id" in f]
    for i, f in enumerate(report["findings"]):
        for c in f.get("contradicts", []) if isinstance(f, dict) else []:
            if c not in ids:
                errs.append(f"findings[{i}].contradicts names unknown id `{c}`")
    return errs


# Nerd Font icons: nf-fa-ban, nf-fa-times_circle, nf-fa-lightbulb_o, nf-fa-question_circle.
ICONS = {"blocker": "\uf05e", "should fix": "\uf057", "consider": "\uf0eb", "question": "\uf059"}


def letters(i):
    """0 -> a, 25 -> z, 26 -> aa: the finding's place within its group."""
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(97 + r) + s
    return s


def cell(value):
    return value.replace("|", "\\|").replace("\n", "<br>")


def split_item(item):
    """"`name`, what it is" -> ("`name`", "what it is")."""
    name, sep, what = re.match(r"((?:`[^`]*`|[^,`])*)(, )?(.*)", item, re.S).groups()
    return (name, what) if sep else (item, "")


def grouped(report):
    """[((item, file), [(label, finding), ...]), ...]: the group with the most urgent finding first."""
    groups = {}
    for f in report["findings"]:
        groups.setdefault((f["item"], f["file"]), []).append(f)
    for findings in groups.values():
        findings.sort(key=lambda f: (SEVERITIES.index(f["severity"]), f["line"]))
    order = sorted(groups, key=lambda g: (SEVERITIES.index(groups[g][0]["severity"]), g[1], g[0]))
    return [(g, [(f"f{n}{letters(i)}", f) for i, f in enumerate(groups[g])]) for n, g in enumerate(order, 1)]


def todo_subjects(report):
    """"f1a [should fix] against_one: <summary>" per finding, in report order."""
    return [f"{label} [{f['severity']}] {split_item(item)[0].replace('`', '')}: {f['summary']}"
            for (item, _), findings in grouped(report) for label, f in findings]


def render(report):
    reviewers = report["reviewer"] if isinstance(report["reviewer"], list) else [report["reviewer"]]
    rows = [("Reviewers", ", ".join(reviewers))]
    if "orchestrator" in report:
        rows.append(("Orchestrator", report["orchestrator"]))
    rows.append(("Time", report["time"]))
    rows += report["facts"].items()
    out = ["| Field | Value |", "|---|---|"] + [f"| {cell(k)} | {cell(v)} |" for k, v in rows]

    groups = grouped(report)
    ids = {f["id"]: label for _, findings in groups for label, f in findings if "id" in f}

    if not report["findings"]:
        out += ["", "Nothing found."]
    for (item, file), findings in groups:
        # "`name`, what it is": the name is the heading, the rest a line under it.
        name, what = split_item(item)
        out += ["", "---", "", f"# {name}"] + ([what] if what else []) + [f"in `{file}`"]
        for label, f in findings:
            out += ["", f"## {ICONS[f['severity']]} {f['severity']} ({label}): {f['summary']}",
                    f"Where: `{file}:{f['line']}`"]
            sections = [
                ("Explanation", f["claim"]),
                ("Fix", f["fix"]),
                ("Reference", f["rule"]),
                ("Evidence", "\n".join(f"- {e}" for e in f["evidence"])),
            ]
            if f.get("contradicts"):
                sections.append(("Contradicts", ", ".join(ids[c] for c in f["contradicts"])))
            for title, text in sections:
                out += ["", f"### {title}", text]

    for key, title in (("not_checked", "Not checked"), ("searched", "Searched")):
        if report[key]:
            out += ["", "---", "", f"# {title}"] + [f"- {s}" for s in report[key]]
    return "\n".join(out) + "\n"


def main():
    args = sys.argv[1:]
    if len(args) != 2 or args[0] not in ("validate", "render", "todo", "checklist"):
        sys.exit(__doc__)
    try:
        with open(args[1]) as fh:
            report = json.load(fh)
    except (OSError, json.JSONDecodeError) as e:
        sys.exit(f"cannot read {args[1]}: {e}")
    errs = errors(report)
    if errs:
        sys.exit("invalid report:\n" + "\n".join(f"- {e}" for e in errs))
    if args[0] == "validate":
        print("valid")
    elif args[0] == "render":
        print(render(report), end="")
    elif args[0] == "todo":
        print(json.dumps({"action": "create", "tasks": [{"subject": s} for s in todo_subjects(report)]},
                         ensure_ascii=False))
    else:
        print("".join(f"- [ ] {s}\n" for s in todo_subjects(report)), end="")


if __name__ == "__main__":
    main()
