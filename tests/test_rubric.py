import unittest
from pathlib import Path

from goldenforge import Dimension, Rubric

EXAMPLE_RUBRIC = Path(__file__).resolve().parent.parent / "examples" / "rubric.json"


def make_dimension(key="faithfulness"):
    return Dimension(key=key, label=key, levels={1: "misses the point", 2: "gets it"})


class DimensionTest(unittest.TestCase):
    def test_rejects_empty_levels(self):
        with self.assertRaises(ValueError):
            Dimension(key="k", label="k", levels={})

    def test_rejects_non_integer_levels(self):
        with self.assertRaises(ValueError):
            Dimension(key="k", label="k", levels={"1": "bad"})

    def test_scale_is_sorted(self):
        dim = Dimension(key="k", label="k", levels={3: "c", 1: "a", 2: "b"})
        self.assertEqual(dim.scale, [1, 2, 3])

    def test_payload_levels_are_string_keys_in_score_order(self):
        dim = Dimension(key="k", label="K", levels={10: "j", 2: "b", 1: "a"})
        self.assertEqual(list(dim.to_payload()["levels"]), ["1", "2", "10"])


class RubricTest(unittest.TestCase):
    def test_rejects_no_dimensions(self):
        with self.assertRaises(ValueError):
            Rubric(name="r", dimensions=[])

    def test_rejects_duplicate_dimension_keys(self):
        with self.assertRaises(ValueError):
            Rubric(name="r", dimensions=[make_dimension(), make_dimension()])

    def test_from_dict_turns_level_keys_into_integers(self):
        rubric = Rubric.from_dict({"dimensions": [{"key": "k", "levels": {"2": "b", "1": "a"}}]})
        self.assertEqual(rubric.dimensions[0].scale, [1, 2])

    def test_from_dict_defaults(self):
        rubric = Rubric.from_dict({"dimensions": [{"key": "k", "levels": {"1": "a"}}]})
        self.assertEqual(rubric.dimensions[0].label, "k")
        self.assertEqual((rubric.name, rubric.version, rubric.hard_failures), ("rubric", "v0", []))

    def test_hard_failure_lookup(self):
        rubric = Rubric(name="r", dimensions=[make_dimension()], hard_failures=["pii_leak"])
        self.assertTrue(rubric.is_hard_failure("pii_leak"))
        self.assertFalse(rubric.is_hard_failure("borderline"))
        self.assertFalse(rubric.is_hard_failure(None))

    def test_example_rubric_loads(self):
        rubric = Rubric.from_json(EXAMPLE_RUBRIC)
        self.assertEqual([d.key for d in rubric.dimensions],
                         ["faithfulness", "actionability", "concision"])
        self.assertEqual(rubric.hard_failures, ["fabricated_detail", "pii_leak"])
        self.assertEqual(rubric.dimensions[0].scale, [1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
