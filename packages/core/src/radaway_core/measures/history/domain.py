"""History as commits of changed files, and the hotspots and couplings ranked from it."""

import itertools
import operator
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import msgspec

from radaway_core.util.ranking import rank_top

MIN_TOGETHER = 3
WHOLE_HISTORY = -1
PAIR_SIZE = 2
FILES_PART = operator.attrgetter('files')
COUPLING_ORDER = operator.attrgetter('ratio', 'together')
TOUCHES_ORDER = operator.attrgetter('commits', 'lines_changed')


class Hotspot(msgspec.Struct, frozen=True, kw_only=True):
    file: str
    commits: int
    lines_changed: int

    def describe_line(self) -> str:
        return f'hotspot {self.file}: {self.commits} commits, {self.lines_changed} lines changed'


class Coupling(msgspec.Struct, frozen=True, kw_only=True):
    pair: tuple[str, str]
    together: int
    ratio: float

    def describe_line(self) -> str:
        first, second = self.pair
        return f'coupled {first} and {second}: {self.together} times, ratio {self.ratio}'


class HistoryReport(msgspec.Struct, frozen=True, kw_only=True):
    commits_read: int
    hotspots: Sequence[Hotspot] = ()
    co_change: Sequence[Coupling] = ()

    def describe_lines(self) -> Sequence[str]:
        every_row = itertools.chain(self.hotspots, self.co_change)
        return tuple(row.describe_line() for row in every_row)


@dataclass(frozen=True, slots=True, kw_only=True)
class RankingOptions:
    top: int = 15
    widest_commit: int = 12


@dataclass(frozen=True, slots=True, kw_only=True)
class Rename:
    old: str
    new: str
    lines: int = 0


@dataclass(frozen=True, slots=True, kw_only=True)
class CommitRange:
    base: str
    tip: str


@dataclass(frozen=True, slots=True, kw_only=True)
class ReadOptions:
    follow_renames: bool = False
    span: CommitRange | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Commit:
    files: tuple[str, ...]
    lines: Counter[str]
    subject: str = ''
    renames: Sequence[Rename] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class FilePair:
    first: str
    second: str


def measure_coupling(pair: FilePair, together: int, touched: Counter[str]) -> Coupling:
    shared = min(touched[pair.first], touched[pair.second])
    ratio = round(together / shared, 2)
    return Coupling(pair=(pair.first, pair.second), together=together, ratio=ratio)


@dataclass(frozen=True, slots=True, kw_only=True)
class History:
    commits: Sequence[Commit] = ()

    def count_touches(self) -> Counter[str]:
        touched = itertools.chain.from_iterable(map(FILES_PART, self.commits))
        return Counter(touched)

    def count_churn(self) -> Counter[str]:
        churned = Counter[str]()
        for commit in self.commits:
            churned.update(commit.lines)
        return churned

    def rank_hotspots(self, top: int) -> Sequence[Hotspot]:
        churned = self.count_churn()
        touched = (
            Hotspot(file=name, commits=count, lines_changed=churned[name])
            for name, count in self.count_touches().items()
        )
        return rank_top(touched, TOUCHES_ORDER, top)

    def count_pairs(self, widest: int) -> Counter[FilePair]:
        narrow = tuple(commit for commit in self.commits if len(commit.files) <= widest)
        combined = (itertools.combinations(commit.files, PAIR_SIZE) for commit in narrow)
        pairs = itertools.chain.from_iterable(combined)
        return Counter(FilePair(first=first, second=second) for first, second in pairs)

    def rank_couplings(self, options: RankingOptions) -> Sequence[Coupling]:
        touched = self.count_touches()
        pairs = self.count_pairs(options.widest_commit)
        frequent = {pair: together for pair, together in pairs.items() if together >= MIN_TOGETHER}
        ranked = tuple(
            measure_coupling(pair, together, touched) for pair, together in frequent.items()
        )
        return rank_top(ranked, COUPLING_ORDER, options.top)

    def build_report(self, options: RankingOptions) -> HistoryReport:
        return HistoryReport(
            commits_read=len(self.commits),
            hotspots=self.rank_hotspots(options.top),
            co_change=self.rank_couplings(options),
        )
