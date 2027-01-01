"""A None test is defensive only where the value's truthiness would give the same answer."""

import contextlib
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_core.checks.detectors.domain import Limits
from radaway_core.checks.detectors.nones import DefensiveNones
from radaway_testkit.sources import SourceTree

if TYPE_CHECKING:
    from collections.abc import Generator

    from radaway_core.checks.detectors.domain import Detector

BUFFER = """
    from dataclasses import dataclass
    from pathlib import Path
    from typing import Protocol


    @dataclass
    class State:
        completions: tuple[str, ...]


    class Basket:
        def __len__(self) -> int:
            return 0


    class Store(Protocol):
        def read(self) -> str: ...


    @dataclass
    class Buffer:
        state: State | None
        folder: Path | None
        basket: Basket | None
        store: Store | None
        port: int | None
        label: str | None


    def read_{member}(buffer: Buffer, ready: bool) -> bool:
        value = buffer.{member}
        return value is not None and {companion}
    """


@pytest.fixture(scope='module')
def none_detector() -> Detector:
    return DefensiveNones(limits=Limits())


@contextlib.contextmanager
def open_tree() -> Generator[SourceTree]:
    with tempfile.TemporaryDirectory() as folder:
        yield SourceTree(root=Path(folder))


def find_defensive(detector: Detector, *, member: str, companion: str) -> set[str]:
    code = BUFFER.format(member=member, companion=companion)
    with open_tree() as tree:
        found = detector.find_problems(tree.load({'pkg/code.py': code}))
        return {finding.summary for finding in found}


class TestRedundantNoneTests:
    truthy_members = st.sampled_from(('state', 'folder'))
    any_members = st.sampled_from(('state', 'folder', 'basket', 'store', 'port', 'label'))
    unrelated_companions = st.sampled_from(('ready', 'value != ready', 'not ready'))
    truth_companions = st.sampled_from(('value', 'bool(value)'))

    @given(member=truthy_members, companion=unrelated_companions)
    def test_a_type_that_is_never_falsy_needs_no_none_test(
        self, none_detector: Detector, member: str, companion: str
    ) -> None:
        assert find_defensive(none_detector, member=member, companion=companion)

    @given(member=any_members, companion=truth_companions)
    def test_a_truth_test_beside_it_already_covers_none(
        self, none_detector: Detector, member: str, companion: str
    ) -> None:
        assert find_defensive(none_detector, member=member, companion=companion)

    def test_a_length_test_beside_it_already_covers_none(self, none_detector: Detector) -> None:
        assert find_defensive(none_detector, member='basket', companion='len(value) > 0')

    def test_an_empty_text_test_beside_it_already_covers_none(
        self, none_detector: Detector
    ) -> None:
        assert find_defensive(none_detector, member='label', companion="value != ''")


class TestMeaningfulNoneTests:
    falsy_members = st.sampled_from(('basket', 'store', 'port', 'label'))
    other_companions = st.sampled_from(('ready', 'value != ready', 'not value'))

    @pytest.mark.regression
    @given(member=falsy_members, companion=other_companions)
    @example(member='port', companion='value > 1').via('every None test before and was reported')
    def test_a_value_that_may_be_falsy_keeps_its_none_test(
        self, none_detector: Detector, member: str, companion: str
    ) -> None:
        assert not find_defensive(none_detector, member=member, companion=companion)
