"""A dataclass field satisfies a Protocol property, so it counts as an implementation."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.detectors.abstraction import LonelyAbstractions
from radaway_core.checks.detectors.domain import Limits

if TYPE_CHECKING:
    from radaway_core.checks.detectors.domain import Detector
    from radaway_testkit.sources import SourceTree

PROTOCOL = """
from typing import Protocol


class Detector(Protocol):
    @property
    def name(self) -> str: ...

    def find(self) -> list[str]: ...
"""
TWO_BY_FIELD = """
from dataclasses import dataclass


@dataclass(frozen=True)
class First:
    name: str = 'first'

    def find(self) -> list[str]:
        return []


@dataclass(frozen=True)
class Second:
    name: str = 'second'

    def find(self) -> list[str]:
        return ['x']
"""
ONE_BY_FIELD = """
from dataclasses import dataclass


@dataclass(frozen=True)
class First:
    name: str = 'first'

    def find(self) -> list[str]:
        return []
"""


class TestLonelyAbstractions:
    @pytest.fixture
    def detector(self) -> Detector:
        return LonelyAbstractions(limits=Limits())

    def count_lonely(
        self, source_tree: SourceTree, detector: Detector, implementations: str
    ) -> int:
        corpus = source_tree.load({'pkg/protocol.py': PROTOCOL, 'pkg/impl.py': implementations})
        found = tuple(detector.find_problems(corpus))
        return len(found)

    def test_two_implementations_by_field_are_not_lonely(
        self, source_tree: SourceTree, detector: Detector
    ) -> None:
        assert self.count_lonely(source_tree, detector, TWO_BY_FIELD) == 0

    def test_one_implementation_by_field_is_lonely(
        self, source_tree: SourceTree, detector: Detector
    ) -> None:
        assert self.count_lonely(source_tree, detector, ONE_BY_FIELD) == 1
