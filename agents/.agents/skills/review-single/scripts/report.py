#!/usr/bin/env python3
"""Validate a review report against ../report.schema.json, or render it as markdown.

Usage: report.py validate <report.json>
       report.py render <report.json>
"""

import json
import sys

SEVERITIES = ["should fix", "consider", "question"]
STATUSES = ["passes", "fails", "n/a"]
FINDING_REQUIRED = ["severity", "file", "line", "item", "rule", "claim", "evidence", "fix"]
FINDING_OPTIONAL = ["id", "contradicts"]
TOP = ["reviewer", "facts", "rules", "findings", "searched", "not_checked"]


# Hand-rolled instead of `jsonschema`, so that a review needs nothing installed.
def errors(report):
    if not isinstance(report, dict):
        return ["the report is not a JSON object"]
    errs = [f"missing field `{k}`" for k in TOP if k not in report]
    errs += [f"unknown field `{k}`" for k in report if k not in TOP]
    if errs:
        return errs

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
        for k in ["file", "item", "rule", "claim", "evidence", "fix", "id"]:
            if k in f and not isinstance(f[k], str):
                errs.append(f"{where}.{k} must be a string")
        if "contradicts" in f and not (isinstance(f["contradicts"], list) and all(isinstance(c, str) for c in f["contradicts"])):
            errs.append(f"{where}.contradicts must be a list of ids")

    ids = [f["id"] for f in report["findings"] if isinstance(f, dict) and "id" in f]
    for i, f in enumerate(report["findings"]):
        for c in f.get("contradicts", []) if isinstance(f, dict) else []:
            if c not in ids:
                errs.append(f"findings[{i}].contradicts names unknown id `{c}`")
    return errs


def render(report):
    reviewers = report["reviewer"] if isinstance(report["reviewer"], list) else [report["reviewer"]]
    out = [f"# Review by {', '.join(reviewers)}", ""]
    out += [f"**{name}**: {value}  " for name, value in report["facts"].items()]

    # Group by file, then by item; the group with the most urgent finding comes first.
    groups = {}
    for f in report["findings"]:
        groups.setdefault((f["file"], f["item"]), []).append(f)
    for findings in groups.values():
        findings.sort(key=lambda f: (SEVERITIES.index(f["severity"]), f["line"]))
    order = sorted(groups, key=lambda g: (SEVERITIES.index(groups[g][0]["severity"]), g))

    numbers = {}
    n = 0
    for g in order:
        for f in groups[g]:
            n += 1
            if "id" in f:
                numbers[f["id"]] = n

    if not report["findings"]:
        out += ["", "Nothing found."]
    n = 0
    last_file = None
    for file, item in order:
        if file != last_file:
            out += ["", f"## `{file}`"]
            last_file = file
        out += ["", f"### `{item}`", ""]
        for f in groups[(file, item)]:
            n += 1
            out.append(f"{n}. **{f['severity']}** `{file}:{f['line']}`: {f['claim']}")
            out.append(f"   - Rule: {f['rule']}")
            if "\n" in f["evidence"]:
                out += ["   - Evidence:", "", "     ```"]
                out += [f"     {line}" for line in f["evidence"].splitlines()]
                out += ["     ```", ""]
            else:
                out.append(f"   - Evidence: {f['evidence']}")
            out.append(f"   - Fix: {f['fix']}")
            if f.get("contradicts"):
                out.append(f"   - Contradicts: {', '.join(str(numbers[c]) for c in f['contradicts'])}")

    for key, title in (("not_checked", "Not checked"), ("searched", "Searched")):
        if report[key]:
            out += ["", f"## {title}", ""] + [f"- {s}" for s in report[key]]
    return "\n".join(out) + "\n"


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("validate", "render"):
        sys.exit(__doc__)
    try:
        with open(sys.argv[2]) as fh:
            report = json.load(fh)
    except (OSError, json.JSONDecodeError) as e:
        sys.exit(f"cannot read {sys.argv[2]}: {e}")
    errs = errors(report)
    if errs:
        sys.exit("invalid report:\n" + "\n".join(f"- {e}" for e in errs))
    print("valid" if sys.argv[1] == "validate" else render(report), end="\n" if sys.argv[1] == "validate" else "")


if __name__ == "__main__":
    main()
