"""The round-four smells written the right way: none of these may fire."""

import itertools
import shutil
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

import msgspec

__all__ = ('Settings', 'show_lines')

SETUP_KIND = 'setup'
TEST_PREFIX = 'test'

Threshold = Annotated[int, msgspec.Meta(ge=0)]


class Vector:
    __slots__ = ('x_axis', 'y_axis')


def open_pack() -> Path:
    return Path.cwd()


def locate_tool() -> str:
    return shutil.which('tool') or ''


@dataclass(frozen=True, slots=True, kw_only=True)
class Settings:
    root: Path = field(default_factory=open_pack)
    executable: str = field(default_factory=locate_tool)

    @classmethod
    def configure(cls, executable: str) -> Settings:
        return cls(executable=executable)


class Limits(msgspec.Struct, frozen=True, kw_only=True):
    scatter_sites: Threshold = 3


def map_steps(lines: Sequence[str]) -> dict[int, str]:
    steps = itertools.islice(lines, 1, None)
    return dict(enumerate(steps, start=1))


def show_lines(lines: Sequence[str]) -> None:
    print('\n'.join(lines))


def count_setups(kinds: Sequence[str]) -> int:
    setups = [kind for kind in kinds if kind == SETUP_KIND]
    return len(setups)


def group_tests(kinds: Sequence[str], counts: Counter[str]) -> None:
    tests = [kind for kind in kinds if kind.startswith(TEST_PREFIX)]
    counts.update(tests)
