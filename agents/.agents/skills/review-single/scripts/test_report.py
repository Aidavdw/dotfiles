import copy
import unittest

from report import errors, letters, render, todo_subjects

FINDING = {
    "severity": "consider", "file": "src/a.rs", "line": 3, "item": "area",
    "summary": "Reads the data twice.",
    "rule": "guide § Passes", "claim": "Two passes.", "evidence": ["x", "y"], "fix": "Fuse them.",
}
REPORT = {
    "orchestrator": "geopolars-kernel",
    "time": "2026-12-07T16:35:00+01:00",
    "reviewer": ["performance", "helpers"],
    "facts": {"Shape": "flat"},
    "rules": [{"rule": "r", "status": "fails", "why": "w"}],
    "findings": [
        dict(FINDING, id="a", contradicts=["b"]),
        dict(FINDING, severity="should fix", file="src/b.rs", line=9, id="b", contradicts=["a"]),
        dict(FINDING, severity="question", line=1),
    ],
    "searched": ["fn area"],
    "not_checked": [],
}


class Test(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(errors(REPORT), [])

    def test_invalid(self):
        bad = copy.deepcopy(REPORT)
        bad["findings"][0]["severity"] = "nit"
        bad["findings"][1]["line"] = 0
        bad["findings"][2]["contradicts"] = ["nope"]
        bad["findings"][2]["evidence"] = "x; y"
        del bad["searched"]
        self.assertEqual(len(errors(bad)), 1)  # a missing top-level field stops the rest
        bad["searched"] = []
        self.assertEqual(len(errors(bad)), 4)

    def test_render_groups_by_urgency_then_severity(self):
        out = render(REPORT)
        self.assertLess(out.index("src/b.rs"), out.index("src/a.rs"))
        self.assertIn("## \uf057 should fix (f1a): Reads the data twice.\nWhere: `src/b.rs:9`\n\n### Explanation\nTwo passes.\n", out)
        self.assertIn("## \uf0eb consider (f2a)", out)
        self.assertIn("## \uf059 question (f2b)", out)
        self.assertIn("## \uf05e blocker (f1a)", render(dict(REPORT, findings=[dict(FINDING, severity="blocker")])))
        self.assertIn("### Contradicts\nf1a", out)
        self.assertIn("### Contradicts\nf2a", out)
        self.assertIn("### Evidence\n- x\n- y", out)
        self.assertNotIn("Not checked", out)
        self.assertIn("| Orchestrator | geopolars-kernel |\n| Time | 2026-12-07T16:35:00+01:00 |\n", out)

    def test_render_item_heading(self):
        f = dict(FINDING, item="`f(a, b)`, the helper | x")
        out = render(dict(REPORT, findings=[f], facts={"a|b": "c"}))
        self.assertIn("# `f(a, b)`\nthe helper | x\nin `src/a.rs`\n", out)
        self.assertIn("| a\\|b | c |", out)

    def test_single_report_has_no_orchestrator(self):
        single = {k: v for k, v in REPORT.items() if k != "orchestrator"}
        self.assertEqual(errors(single), [])
        self.assertNotIn("Orchestrator", render(single))

    def test_todo_subjects_match_render_labels(self):
        f = dict(FINDING, item="`f(a, b)`, the helper")
        self.assertEqual(todo_subjects(dict(REPORT, findings=[FINDING, dict(f, severity="should fix")])), [
            "f1a [should fix] f(a, b): Reads the data twice.",
            "f2a [consider] area: Reads the data twice.",
        ])

    def test_letters(self):
        self.assertEqual([letters(0), letters(25), letters(26)], ["a", "z", "aa"])

if __name__ == "__main__":
    unittest.main()
