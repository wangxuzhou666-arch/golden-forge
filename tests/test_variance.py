import unittest

from goldenforge import Run, diagnose, diagnose_case, majority
from goldenforge.variance import JUDGE_VARIANCE, STABLE, SYSTEM_VARIANCE, UNDETERMINED


def make_runs(case_id, scores, outputs):
    return [Run(case_id, score, output) for score, output in zip(scores, outputs)]


class MajorityTest(unittest.TestCase):
    def test_tie_goes_to_the_first_value_seen(self):
        self.assertEqual(majority([2, 3, 3, 2]), 2)

    def test_empty_input_returns_the_default(self):
        self.assertIsNone(majority([]))
        self.assertEqual(majority([], default=0), 0)


class DiagnoseCaseTest(unittest.TestCase):
    def test_agreeing_scores_are_stable_even_when_outputs_differ(self):
        verdict = diagnose_case(make_runs("c", [3, 3, 3], ["a", "b", "c"]))
        self.assertEqual(verdict.diagnosis, STABLE)
        self.assertEqual(verdict.agreement, 1.0)

    def test_same_output_scored_differently_is_judge_variance(self):
        verdict = diagnose_case(make_runs("c", [3, 2, 3], ["same"] * 3))
        self.assertEqual(verdict.diagnosis, JUDGE_VARIANCE)
        self.assertEqual(verdict.distinct_outputs, 1)
        self.assertEqual(verdict.majority, 3)
        self.assertEqual(verdict.agreement, 0.6667)

    def test_different_outputs_are_system_variance(self):
        verdict = diagnose_case(make_runs("c", [1, 2, 1], ["a", "b", "c"]))
        self.assertEqual(verdict.diagnosis, SYSTEM_VARIANCE)
        self.assertEqual(verdict.distinct_outputs, 3)
        self.assertIn("3 different outputs", verdict.advice)

    def test_an_uncaptured_output_on_any_run_leaves_the_cause_undetermined(self):
        verdict = diagnose_case(make_runs("c", [1, 2, 1], ["a", None, "a"]))
        self.assertEqual(verdict.diagnosis, UNDETERMINED)
        self.assertIsNone(verdict.distinct_outputs)

    def test_spread_is_the_population_stdev_of_numeric_scores(self):
        verdict = diagnose_case(make_runs("c", [1, 3], ["a", "a"]))
        self.assertEqual(verdict.spread, 1.0)

    def test_spread_ignores_booleans_and_text_labels(self):
        verdict = diagnose_case(make_runs("c", [True, False, "pass"], ["a"] * 3))
        self.assertIsNone(verdict.spread)

    def test_no_runs_is_an_error(self):
        with self.assertRaises(ValueError):
            diagnose_case([])


class DiagnoseTest(unittest.TestCase):
    def test_runs_are_grouped_by_case_in_first_seen_order(self):
        interleaved = [Run("b", 2, "x"), Run("a", 1, "y"), Run("b", 2, "x"),
                       Run("a", 2, "y"), Run("b", 2, "x"), Run("a", 1, "y")]
        report = diagnose(interleaved)
        self.assertEqual([v.case_id for v in report.verdicts], ["b", "a"])
        self.assertEqual(report.by_diagnosis, {STABLE: 1, JUDGE_VARIANCE: 1})
        self.assertEqual([v.case_id for v in report.unstable], ["a"])

    def test_too_few_runs_are_undetermined_rather_than_stable(self):
        verdict = diagnose(make_runs("c", [3, 3], ["x", "x"])).verdicts[0]
        self.assertEqual(verdict.diagnosis, UNDETERMINED)
        self.assertIn("Only 2 run(s)", verdict.advice)

    def test_too_few_runs_still_report_their_real_agreement(self):
        agreeing = diagnose(make_runs("c", [3, 3], ["x", "x"])).verdicts[0]
        split = diagnose(make_runs("d", [2, 4], ["x", "y"])).verdicts[0]
        single = diagnose(make_runs("e", [3], ["x"])).verdicts[0]
        self.assertEqual(agreeing.agreement, 1.0)
        self.assertEqual(split.agreement, 0.5)
        self.assertEqual(single.agreement, 1.0)

    def test_min_runs_is_configurable(self):
        verdict = diagnose(make_runs("c", [3, 2], ["x", "x"]), min_runs=2).verdicts[0]
        self.assertEqual(verdict.diagnosis, JUDGE_VARIANCE)

    def test_summary_lists_nonzero_diagnoses_in_a_fixed_order(self):
        report = diagnose(make_runs("a", [1, 2, 1], ["y"] * 3) + make_runs("b", [2, 2, 2], ["x"] * 3))
        self.assertEqual(report.summary(), "stable 1/2 | judge_variance 1/2")

    def test_summary_of_no_runs(self):
        self.assertEqual(diagnose([]).summary(), "no cases")


if __name__ == "__main__":
    unittest.main()
