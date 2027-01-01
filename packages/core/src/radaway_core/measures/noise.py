"""How often each check fires per thousand code lines, against the limit it must stay under."""

from typing import TYPE_CHECKING

import msgspec

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.measures.dosimeter.domain import Reading

LINES_PER_KLOC = 1000
FEWEST_LINES = 1
DENSITY_DIGITS = 1


class NoiseVerdict(msgspec.Struct, frozen=True, kw_only=True):
    check: str
    hits: int
    density: float
    limit: float

    @property
    def passed(self) -> bool:
        return self.density <= self.limit

    def describe_line(self) -> str:
        status = 'PASS' if self.passed else 'FAIL'
        measured = f'{self.hits} hits, {self.density} per KLOC (limit {self.limit})'
        return f'{status} noise {self.check}: {measured}'


def measure_noise(reading: Reading, limit: float) -> Sequence[NoiseVerdict]:
    thousands = max(reading.code_lines, FEWEST_LINES) / LINES_PER_KLOC
    counted = reading.count_kinds()
    densities = {name: round(hits / thousands, DENSITY_DIGITS) for name, hits in counted.items()}
    ordered = sorted(densities.items())
    return tuple(
        NoiseVerdict(check=name, hits=counted[name], density=density, limit=limit)
        for name, density in ordered
    )
