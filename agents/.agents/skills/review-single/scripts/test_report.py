import copy
import unittest

from report import errors, render

FINDING = {
    "severity": "consider", "file": "src/a.rs", "line": 3, "item": "area",
    "rule": "guide § Passes", "claim": "Two passes.", "evidence": "x\ny", "fix": "Fuse them.",
}
REPORT = {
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
        del bad["searched"]
        self.assertEqual(len(errors(bad)), 1)  # a missing top-level field stops the rest
        bad["searched"] = []
        self.assertEqual(len(errors(bad)), 3)

    def test_render_orders_by_urgency_then_severity(self):
        out = render(REPORT)
        self.assertLess(out.index("src/b.rs"), out.index("src/a.rs"))
        self.assertIn("1. **should fix** `src/b.rs:9`", out)
        self.assertIn("2. **consider** `src/a.rs:3`", out)
        self.assertIn("3. **question** `src/a.rs:1`", out)
        self.assertIn("Contradicts: 2", out)
        self.assertIn("Contradicts: 1", out)
        self.assertNotIn("Not checked", out)


if __name__ == "__main__":
    unittest.main()
