import itertools
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

type Level = Literal['fail', 'suspect', 'ok']
type Address = str | bytes


@dataclass(frozen=True, slots=True, kw_only=True)
class Evidence:
    level: Level
    weight: int


@dataclass(frozen=True, slots=True, kw_only=True)
class RunResult:
    exit_code: int = 0
    duration_seconds: float = 0.0


@dataclass(frozen=True, slots=True, kw_only=True)
class Pod:
    init_statuses: Sequence[str] = ()
    main_statuses: Sequence[str] = ()

    @property
    def has_statuses(self) -> bool:
        return bool(self.init_statuses) or bool(self.main_statuses)

    def list_statuses(self) -> list[str]:
        return list(itertools.chain(self.init_statuses, self.main_statuses))


def group_evidence(evidence: Iterable[Evidence]) -> dict[Level, list[Evidence]]:
    grouped: dict[Level, list[Evidence]] = {}
    for item in evidence:
        grouped.setdefault(item.level, []).append(item)
    return grouped


def sum_weights(evidence: Iterable[Evidence]) -> int:
    return sum(item.weight for item in evidence)


def read_settings(path: Path) -> str:
    try:
        return path.read_text(encoding='utf-8')
    except FileNotFoundError:
        return ''


def find_heaviest(evidence: Sequence[Evidence]) -> Evidence | None:
    return max(evidence, key=read_weight, default=None)


def read_weight(item: Evidence) -> int:
    return item.weight


def build_target(root: Path, name: str) -> Path:
    return root.joinpath('jobs', name)
