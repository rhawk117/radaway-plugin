"""A dataclass field satisfies a Protocol property, so it counts as an implementation."""

from typing import TYPE_CHECKING

import pytest
from radaway_radengine.detectors.abstraction import LonelyAbstractions
from radaway_radengine.detectors.domain import Limits
from radaway_testkit.sources import SourceTree

if TYPE_CHECKING:
    from pathlib import Path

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
    def tree(self, tmp_path: Path) -> SourceTree:
        return SourceTree(root=tmp_path)

    def count_lonely(self, tree: SourceTree, implementations: str) -> int:
        corpus = tree.load({'pkg/protocol.py': PROTOCOL, 'pkg/impl.py': implementations})
        return len(list(LonelyAbstractions(limits=Limits()).find_problems(corpus)))

    def test_two_implementations_by_field_are_not_lonely(self, tree: SourceTree) -> None:
        assert self.count_lonely(tree, TWO_BY_FIELD) == 0

    def test_one_implementation_by_field_is_lonely(self, tree: SourceTree) -> None:
        assert self.count_lonely(tree, ONE_BY_FIELD) == 1
