"""How often a rule fires per thousand code lines, against the limit it must stay under."""

import msgspec

LINES_PER_KLOC = 1000


class NoiseVerdict(msgspec.Struct, frozen=True, kw_only=True):
    rule: str
    hits: int
    density: float
    limit: float

    @property
    def passed(self) -> bool:
        return self.density <= self.limit

    def describe_line(self) -> str:
        status = 'PASS' if self.passed else 'FAIL'
        measured = f'{self.hits} hits, {self.density} per KLOC (limit {self.limit})'
        return f'{status} noise {self.rule}: {measured}'
