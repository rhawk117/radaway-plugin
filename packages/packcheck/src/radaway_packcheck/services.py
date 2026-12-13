"""Scans corpora with the rule pack and prices each rule's hits against the code lines read."""

import itertools
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_core.lines import count_files_lines
from radaway_core.sources import find_python_files

from radaway_packcheck.domain import LINES_PER_KLOC, NoiseVerdict

FEWEST_LINES = 1
DENSITY_DIGITS = 1

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_astgrep import RuleScanner


@dataclass(frozen=True, slots=True, kw_only=True)
class NoiseMeter:
    scanner: RuleScanner
    limit: float

    def count_hits(self, corpora: Sequence[Path], rule: str) -> dict[str, int]:
        hits = Counter(hit.rule_id for hit in self.scanner.scan(corpora))
        return {rule: hits[rule]} if rule else dict(hits)

    def measure_noise(self, corpora: Sequence[Path], rule: str) -> Sequence[NoiseVerdict]:
        found = itertools.chain.from_iterable(map(find_python_files, corpora))
        lines = count_files_lines(tuple(found))
        thousands = max(lines, FEWEST_LINES) / LINES_PER_KLOC
        counted = sorted(self.count_hits(corpora, rule).items())
        return tuple(self.judge_noise(name, count, thousands) for name, count in counted)

    def judge_noise(self, rule: str, hits: int, thousands: float) -> NoiseVerdict:
        density = round(hits / thousands, DENSITY_DIGITS)
        return NoiseVerdict(rule=rule, hits=hits, density=density, limit=self.limit)
