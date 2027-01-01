"""The rule pack's records: a rule as written, the weight of every finding, and the grades."""

from collections.abc import Sequence
from typing import TYPE_CHECKING

import msgspec

from radaway_core.checks.taxonomy import Principle

if TYPE_CHECKING:
    from radaway_core.settings import WeightOverrides


PYTHON_NAMES = frozenset(('python', 'py'))


class RuleMetadata(msgspec.Struct, frozen=True, kw_only=True):
    principle: Principle


class RuleDocument(msgspec.Struct, frozen=True, kw_only=True):
    rule_id: str = msgspec.field(name='id')
    language: str
    severity: str
    message: str
    metadata: RuleMetadata
    note: str = ''

    @property
    def is_python(self) -> bool:
        return self.language.lower() in PYTHON_NAMES

    @property
    def principle(self) -> Principle:
        return self.metadata.principle


class Grade(msgspec.Struct, frozen=True, kw_only=True):
    name: str
    ceiling: float
    verdict: str


class Scale(msgspec.Struct, frozen=True, kw_only=True):
    lines: int
    gray: int


class Weights(msgspec.Struct, frozen=True, kw_only=True):
    scale: Scale
    severity: dict[str, int] = msgspec.field(default_factory=dict)
    detector: dict[str, int] = msgspec.field(default_factory=dict)
    note: dict[str, str] = msgspec.field(default_factory=dict)
    grade: Sequence[Grade] = ()

    def override(self, overrides: WeightOverrides) -> Weights:
        severity = self.severity | overrides.severity
        detector = self.detector | overrides.detector
        return msgspec.structs.replace(self, severity=severity, detector=detector)

    def weigh_rule(self, severity: str) -> int:
        return self.severity.get(severity, 0)

    def weigh_detector(self, detector: str) -> int:
        return self.detector.get(detector, self.detector['default'])

    def place_dose(self, dose: float) -> Grade:
        fitting = (grade for grade in self.grade if dose <= grade.ceiling)
        return next(fitting, self.grade[-1])

    def measure_dose(self, weight: int, code_lines: int) -> float:
        per_scale = weight * self.scale.lines / max(code_lines, 1)
        return round(per_scale / self.scale.gray, 2)
