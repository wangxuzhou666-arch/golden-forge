import json
import re
import tempfile
import unittest
from pathlib import Path

from goldenforge import Dimension, Example, Rubric, build_label_tool

# The payload is written as one line: `const P = {...};`
PAYLOAD_LINE = re.compile(r"^const P = (.*);$", re.M)


def make_rubric(**kwargs):
    dim = Dimension(key="faithfulness", label="Faithful", levels={1: "no", 2: "yes"})
    return Rubric(name="summary", version="v2", dimensions=[dim], **kwargs)


class BuildLabelToolTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out_path = Path(tmp.name) / "nested" / "tool.html"

    def build(self, examples, rubric=None, **kwargs):
        written = build_label_tool(examples, rubric or make_rubric(), self.out_path, **kwargs)
        page = written.read_text(encoding="utf-8")
        payload = json.loads(PAYLOAD_LINE.search(page).group(1))
        return written, page, payload

    def test_writes_the_file_and_creates_missing_folders(self):
        written, _, _ = self.build([Example(id="a", output="x")])
        self.assertEqual(written, self.out_path)
        self.assertTrue(written.is_file())

    def test_hard_failures_are_dropped_and_counted(self):
        rubric = make_rubric(hard_failures=["pii_leak", "fabricated_detail"])
        examples = [Example(id="leak", output="x", bucket="pii_leak"),
                    Example(id="keep", output="x", bucket="clear_pass"),
                    Example(id="made-up", output="x", bucket="fabricated_detail")]
        _, _, payload = self.build(examples, rubric)
        self.assertEqual([e["id"] for e in payload["examples"]], ["keep"])
        self.assertEqual(payload["dropped_hard_failures"], 2)

    def test_bucket_order_puts_unlisted_buckets_last_and_breaks_ties_by_id(self):
        examples = [Example(id="b2", output="x", bucket="live"),
                    Example(id="z9", output="x", bucket="unlisted"),
                    Example(id="a1", output="x", bucket="borderline"),
                    Example(id="c3", output="x", bucket="clear"),
                    Example(id="a0", output="x", bucket="clear")]
        _, _, payload = self.build(examples, bucket_order=["clear", "borderline", "live"])
        self.assertEqual([e["id"] for e in payload["examples"]], ["a0", "c3", "a1", "b2", "z9"])

    def test_without_bucket_order_the_input_order_is_kept(self):
        examples = [Example(id=i, output="x", bucket=b) for i, b in [("2", "live"), ("1", "clear")]]
        _, _, payload = self.build(examples)
        self.assertEqual([e["id"] for e in payload["examples"]], ["2", "1"])

    def test_title_and_storage_key_default_to_the_rubric(self):
        _, _, payload = self.build([Example(id="a", output="x")])
        self.assertEqual(payload["title"], "summary annotation")
        self.assertEqual(payload["storage_key"], "goldenforge:summary:v2")

    def test_explicit_title_and_storage_key_win(self):
        _, _, payload = self.build([Example(id="a", output="x")], title="T", storage_key="k1")
        self.assertEqual((payload["title"], payload["storage_key"]), ("T", "k1"))

    def test_rubric_is_inlined(self):
        _, _, payload = self.build([Example(id="a", output="x")])
        self.assertEqual(payload["rubric"], make_rubric().to_payload())

    def test_a_script_end_tag_in_model_output_cannot_close_the_script(self):
        hostile = "see </script><img src=x onerror=alert(1)> and </SCRIPT >"
        _, page, payload = self.build([Example(id="a", output=hostile, prompt="<!-- p -->")])
        self.assertEqual(page.lower().count("</script"), 1)
        self.assertNotIn("<!--", page)
        self.assertEqual(payload["examples"][0]["output"], hostile)
        self.assertEqual(payload["examples"][0]["prompt"], "<!-- p -->")

    def test_non_ascii_text_is_kept_readable(self):
        _, page, payload = self.build([Example(id="a", output="面料匹配 café")])
        self.assertIn("面料匹配 café", page)
        self.assertEqual(payload["examples"][0]["output"], "面料匹配 café")

    def test_the_page_loads_nothing_from_the_network(self):
        _, page, _ = self.build([Example(id="a", output="x")])
        self.assertIsNone(re.search(r"(src|href)\s*=\s*[\"']?(https?:)?//", page))
        self.assertNotIn("<link", page)
        self.assertNotIn("@import", page)


if __name__ == "__main__":
    unittest.main()
