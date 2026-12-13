"""Planted smells for the round-four rules: each function or class shows one."""

import shutil
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import msgspec

__all__ = ['Pack', 'Scanner', 'count_kinds']


class Point:
    __slots__ = ['x_axis', 'y_axis']


def open_pack() -> Path:
    return Path.cwd()


def locate_tool() -> str:
    return shutil.which('tool') or ''


@dataclass(frozen=True, slots=True, kw_only=True)
class Scanner:
    root: Path
    executable: str

    @classmethod
    def configure(cls, executable: str) -> Scanner:
        return cls(root=open_pack(), executable=executable)


class Limits(msgspec.Struct, frozen=True, kw_only=True):
    scatter_sites: Annotated[int, msgspec.Meta(ge=0)] = 3


def find_steps(lines: list[str]) -> list[tuple[int, str]]:
    return [(index, line) for index, line in enumerate(lines[1:])]


def show_lines(lines: list[str]) -> None:
    for line in lines:
        print(line)


def count_setups(kinds: list[str]) -> int:
    return sum(1 for kind in kinds if kind == 'setup')


def group_setups(kinds: list[str], counts: Counter[str]) -> None:
    for kind in kinds:
        if kind.startswith('test'):
            counts[kind] += 1
