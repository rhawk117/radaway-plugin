"""Enum members whose values spell out what enum.auto() would produce."""

from typing import TYPE_CHECKING

import pytest
from radaway_radengine.detectors.domain import Limits
from radaway_radengine.detectors.enums import SpelledEnumValues
from radaway_testkit.sources import SourceTree

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_radengine.detectors.domain import Finding

ENUMS = """
import enum


class Reach(enum.StrEnum):
    ALPHA = 'alpha'
    BETA = 'beta'
    GAMMA = 'gamma'


class State(enum.IntEnum):
    OPEN = 1
    CLOSED = 2


class Mode(enum.Flag):
    READ = 1
    WRITE = 2
    EXECUTE = 4


class Grade(enum.StrEnum):
    SEVERE = 'severe dose'
    LETHAL = 'lethal dose'


class Status(enum.IntEnum):
    OK = 200
    MISSING = 404


class Single(enum.StrEnum):
    ONLY = 'only'


class Chained(enum.StrEnum):
    FIRST = SECOND = 'first'
    THIRD = 'third'
"""

SPACE = ' '


def read_class_name(finding: Finding) -> str:
    name, _, _ = finding.summary.partition(SPACE)
    return name


class TestSpelledEnumValues:
    @pytest.fixture
    def summaries(self, tmp_path: Path) -> set[str]:
        corpus = SourceTree(root=tmp_path).load({'pkg/code.py': ENUMS})
        found = SpelledEnumValues(limits=Limits()).find_problems(corpus)
        return set(map(read_class_name, found))

    def test_values_auto_would_produce_are_reported(self, summaries: set[str]) -> None:
        assert summaries == {'Reach', 'State', 'Mode'}
