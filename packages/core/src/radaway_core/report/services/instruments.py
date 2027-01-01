"""The pack's own tools, run in process: a dosimeter reading and function weights."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import msgspec

from radaway_core.checks.selection import open_checks
from radaway_core.measures.dosimeter.scope import build_reading_scope
from radaway_core.measures.dosimeter.services import create_dosimeter
from radaway_core.measures.fallout import weigh_package
from radaway_core.report.domain import ReadingSummary

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_core.checks.rules.scan import RuleScanner
    from radaway_core.measures.dosimeter.domain import Reading
    from radaway_core.measures.fallout import Weight


@dataclass(frozen=True, slots=True, kw_only=True)
class Scope:
    package: Path
    tests: Path
    files: Sequence[Path] = ()

    @property
    def roots(self) -> Sequence[Path]:
        return (self.package, self.tests)

    def take_reading(self, scanner: RuleScanner) -> Reading:
        measured = build_reading_scope(self.roots, self.files)
        dosimeter = create_dosimeter(open_checks(scanner), measured)
        return dosimeter.take_reading()

    def weigh_functions(self) -> Sequence[Weight]:
        return weigh_package(self.roots, self.files).weights


def summarize_reading(reading: Reading) -> ReadingSummary:
    return msgspec.convert(reading, ReadingSummary, from_attributes=True)
