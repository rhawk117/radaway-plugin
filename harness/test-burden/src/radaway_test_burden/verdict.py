"""The verdict on the deciding packages, taken under the decision rule in the README."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from radaway_study.scores import Combined

type Verdict = Literal['passes', 'fails', 'cannot be told']


@dataclass(frozen=True, slots=True, kw_only=True)
class VerdictOptions:
    pass_average: float = 0.55
    pass_floor: float = 0.5
    fail_ceiling: float = 0.55


@dataclass(frozen=True, slots=True, kw_only=True)
class VerdictPolicy:
    combined: Combined | None
    options: VerdictOptions = field(default_factory=VerdictOptions)

    @property
    def has_passing_average(self) -> bool:
        return bool(self.combined and self.combined.average >= self.options.pass_average)

    @property
    def is_range_above_floor(self) -> bool:
        return bool(self.combined and self.combined.low > self.options.pass_floor)

    @property
    def is_range_below_ceiling(self) -> bool:
        return bool(self.combined and self.combined.high < self.options.fail_ceiling)

    @property
    def verdict(self) -> Verdict:
        if self.has_passing_average and self.is_range_above_floor:
            return 'passes'

        if self.is_range_below_ceiling:
            return 'fails'

        return 'cannot be told'
