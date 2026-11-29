"""The README quotes the demo's results. These tests keep those numbers true."""

import importlib.util
import json
import re
import tempfile
import unittest
from pathlib import Path

from goldenforge import Rubric, build_label_tool, diagnose
from goldenforge.variance import JUDGE_VARIANCE, STABLE, SYSTEM_VARIANCE

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def load_demo():
    spec = importlib.util.spec_from_file_location("goldenforge_demo", EXAMPLES_DIR / "demo.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DemoTest(unittest.TestCase):
    def test_each_demo_case_gets_a_different_diagnosis(self):
        report = diagnose(load_demo().RUNS)
        self.assertEqual(report.summary(), "stable 1/3 | judge_variance 1/3 | system_variance 1/3")
        self.assertEqual({v.case_id: v.diagnosis for v in report.verdicts},
                         {"tkt-104": STABLE, "tkt-131": JUDGE_VARIANCE, "tkt-118": SYSTEM_VARIANCE})

    def test_demo_label_tool_filters_the_leaked_identifier_case(self):
        demo = load_demo()
        rubric = Rubric.from_json(EXAMPLES_DIR / "rubric.json")
        with tempfile.TemporaryDirectory() as tmp:
            page = build_label_tool(
                demo.EXAMPLES, rubric, Path(tmp) / "tool.html",
                bucket_order=["clear_pass", "clear_fail", "borderline", "live_sample"],
            ).read_text(encoding="utf-8")
        payload = json.loads(re.search(r"^const P = (.*);$", page, re.M).group(1))
        self.assertEqual([e["id"] for e in payload["examples"]], ["tkt-104", "tkt-118", "tkt-131"])
        self.assertEqual(payload["dropped_hard_failures"], 1)


if __name__ == "__main__":
    unittest.main()
