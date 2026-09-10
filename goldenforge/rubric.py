"""Rubric definition.

A rubric is a set of scored dimensions plus a list of hard failure buckets.

The hard failure list matters more than it looks. Some defects are binary:
a fabricated figure, a leaked identifier, a refusal to answer at all. Scoring
those on a 1 to 4 scale is meaningless, and routing them to a human burns the
scarcest resource in the whole pipeline. They get filtered before annotation
and counted separately.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class Dimension:
    """One scored axis.

    `levels` maps a score to what that score means. Write these so an
    annotator can tell two adjacent levels apart without asking anyone.
    Vague level text is the single biggest source of judge variance.
    """

    key: str
    label: str
    levels: Dict[int, str]
    hint: str = ""

    def __post_init__(self):
        if not self.levels:
            raise ValueError(f"dimension {self.key!r} has no levels")
        bad = [k for k in self.levels if not isinstance(k, int)]
        if bad:
            raise ValueError(f"dimension {self.key!r} has non-integer levels: {bad}")

    @property
    def scale(self) -> List[int]:
        return sorted(self.levels)

    def to_payload(self) -> dict:
        return {
            "key": self.key,
            "label": self.label,
            "hint": self.hint,
            "levels": {str(k): v for k, v in sorted(self.levels.items())},
        }


@dataclass
class Rubric:
    name: str
    dimensions: List[Dimension]
    version: str = "v0"
    hard_failures: List[str] = field(default_factory=list)
    notes: str = ""

    def __post_init__(self):
        if not self.dimensions:
            raise ValueError("a rubric needs at least one dimension")
        keys = [d.key for d in self.dimensions]
        dupes = {k for k in keys if keys.count(k) > 1}
        if dupes:
            raise ValueError(f"duplicate dimension keys: {sorted(dupes)}")

    @classmethod
    def from_dict(cls, raw: dict) -> "Rubric":
        dims = [
            Dimension(
                key=d["key"],
                label=d.get("label", d["key"]),
                hint=d.get("hint", ""),
                levels={int(k): v for k, v in d["levels"].items()},
            )
            for d in raw["dimensions"]
        ]
        return cls(
            name=raw.get("name", "rubric"),
            version=raw.get("version", "v0"),
            dimensions=dims,
            hard_failures=list(raw.get("hard_failures", [])),
            notes=raw.get("notes", ""),
        )

    @classmethod
    def from_json(cls, path) -> "Rubric":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    def is_hard_failure(self, bucket: Optional[str]) -> bool:
        return bucket is not None and bucket in self.hard_failures

    def to_payload(self) -> dict:
        return {
            "name": self.name,
            "version": self.version,
            "notes": self.notes,
            "dimensions": [d.to_payload() for d in self.dimensions],
        }
