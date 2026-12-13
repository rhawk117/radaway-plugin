"""The pack's own tools, run in process: a dosimeter reading and function weights."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_dosimeter.scope import build_reading_scope, resolve_paths
from radaway_dosimeter.services import create_dosimeter
from radaway_fallout.weighing import weigh_package

from radaway_report.domain import ReadingSummary

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_astgrep import RuleScanner
    from radaway_dosimeter.domain import Reading
    from radaway_fallout.weighing import Weight


@dataclass(frozen=True, slots=True, kw_only=True)
class Scope:
    package: Path
    tests: Path
    files: Sequence[Path] = ()

    @property
    def roots(self) -> Sequence[Path]:
        return (self.package, self.tests)

    def take_reading(self, scanner: RuleScanner) -> Reading:
        measured = build_reading_scope(
            packages=(self.package,), tests=(self.tests,), files=self.files
        )
        packages = resolve_paths((self.package,))
        dosimeter = create_dosimeter(scanner=scanner, scope=measured, packages=packages)
        return dosimeter.take_reading()

    def weigh_functions(self) -> Sequence[Weight]:
        return weigh_package(self.roots, self.files).weights


def summarize_reading(reading: Reading) -> ReadingSummary:
    return ReadingSummary(
        dose=reading.dose,
        sickness=reading.sickness,
        weight=reading.weight,
        findings=reading.findings,
        code_lines=reading.code_lines,
    )
