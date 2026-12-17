"""Tell judge variance apart from system variance.

When an eval verdict flips between runs, the reflex is to tighten the rubric.
That is right about half the time and actively harmful the other half, because
the two failure modes have opposite fixes:

  judge variance   the system produced the same output twice and the judge
                   scored it differently. Tighten the rubric.
  system variance  the system produced different outputs. The rubric is fine.
                   Tightening it papers over a real defect in the system.

The usual advice is to read the judge's reasoning across runs and decide by
hand. That works but does not scale. If your eval runner records the output
under test on every run, the same call can be made mechanically: compare the
outputs first, and only fall back to reading reasoning when outputs were not
captured.
"""

from collections import Counter
from dataclasses import dataclass, field
from statistics import pstdev
from typing import Dict, List, Optional, Sequence

STABLE = "stable"
JUDGE_VARIANCE = "judge_variance"
SYSTEM_VARIANCE = "system_variance"
UNDETERMINED = "undetermined"


@dataclass
class Run:
    """One execution of one case.

    `output` is what the system under test produced. Capture it. Without it
    the diagnosis degrades to a guess, which is exactly the state this module
    exists to get you out of.
    """

    case_id: str
    score: object
    output: Optional[str] = None
    reasoning: str = ""


@dataclass
class CaseVerdict:
    case_id: str
    diagnosis: str
    scores: List[object]
    distinct_outputs: Optional[int]
    majority: object
    agreement: float
    advice: str
    spread: Optional[float] = None


def majority(values: Sequence, default=None):
    """Most common value. Ties resolve to the first one seen, not at random."""
    if not values:
        return default
    counts = Counter(values)
    top = max(counts.values())
    for v in values:
        if counts[v] == top:
            return v
    return default


def _agreement(scores: List, maj) -> float:
    """Share of runs that gave the majority score."""
    return round(scores.count(maj) / len(scores), 4)


def _spread(scores: Sequence) -> Optional[float]:
    nums = [s for s in scores if isinstance(s, (int, float)) and not isinstance(s, bool)]
    if len(nums) < 2:
        return None
    return round(pstdev(nums), 4)


def diagnose_case(runs: Sequence[Run]) -> CaseVerdict:
    if not runs:
        raise ValueError("no runs to diagnose")
    case_id = runs[0].case_id
    scores = [r.score for r in runs]
    maj = majority(scores)
    agreement = _agreement(scores, maj)
    outputs = [r.output for r in runs if r.output is not None]
    distinct = len(set(outputs)) if len(outputs) == len(runs) else None

    if len(set(scores)) == 1:
        diagnosis, advice = STABLE, "Scores agree across runs. Nothing to fix."
    elif distinct is None:
        diagnosis = UNDETERMINED
        advice = (
            "Scores disagree but outputs were not captured on every run, so the "
            "cause cannot be isolated. Record the output under test and rerun. "
            "Until then, read the judge reasoning by hand: if it describes the "
            "same output at different scores the judge is unstable, if it "
            "describes different outputs the system is."
        )
    elif distinct == 1:
        diagnosis = JUDGE_VARIANCE
        advice = (
            "Same output scored differently. The judge is unstable. Tighten the "
            "rubric level text until two adjacent levels cannot both apply."
        )
    else:
        diagnosis = SYSTEM_VARIANCE
        advice = (
            "The system produced %d different outputs. The rubric is not the "
            "problem, and tightening it would hide a real defect. Fix the "
            "system prompt or decoding parameters first." % distinct
        )

    return CaseVerdict(
        case_id=case_id,
        diagnosis=diagnosis,
        scores=scores,
        distinct_outputs=distinct,
        majority=maj,
        agreement=agreement,
        advice=advice,
        spread=_spread(scores),
    )


@dataclass
class VarianceReport:
    verdicts: List[CaseVerdict]
    by_diagnosis: Dict[str, int] = field(default_factory=dict)

    @property
    def unstable(self) -> List[CaseVerdict]:
        return [v for v in self.verdicts if v.diagnosis != STABLE]

    def summary(self) -> str:
        total = len(self.verdicts)
        parts = [
            "%s %d/%d" % (k, self.by_diagnosis.get(k, 0), total)
            for k in (STABLE, JUDGE_VARIANCE, SYSTEM_VARIANCE, UNDETERMINED)
            if self.by_diagnosis.get(k)
        ]
        return " | ".join(parts) if parts else "no cases"


def diagnose(runs: Sequence[Run], min_runs: int = 3) -> VarianceReport:
    """Group runs by case and diagnose each one.

    A single run of a flaky case tells you nothing, so cases with fewer than
    `min_runs` executions are reported as undetermined rather than silently
    treated as stable.
    """
    grouped: Dict[str, List[Run]] = {}
    for r in runs:
        grouped.setdefault(r.case_id, []).append(r)

    verdicts = []
    for case_id, group in grouped.items():
        if len(group) < min_runs:
            scores = [r.score for r in group]
            maj = majority(scores)
            verdicts.append(CaseVerdict(
                case_id=case_id,
                diagnosis=UNDETERMINED,
                scores=scores,
                distinct_outputs=None,
                majority=maj,
                agreement=_agreement(scores, maj),
                advice="Only %d run(s). Majority of %d is the floor for a flaky "
                       "case; rerun before drawing any conclusion." % (len(group), min_runs),
                spread=None,
            ))
        else:
            verdicts.append(diagnose_case(group))

    counts = Counter(v.diagnosis for v in verdicts)
    return VarianceReport(verdicts=verdicts, by_diagnosis=dict(counts))
