"""Fallout over the ledger fixture, whose weights were worked out by hand."""

import itertools
from typing import TYPE_CHECKING

import pytest
from radaway_core.measures.fallout import weigh_package
from radaway_testkit.ledger import HAND_WEIGHED

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_core.measures.fallout import FalloutReport


class TestLedgerFallout:
    @pytest.fixture
    def roots(self, repository_root: Path) -> Sequence[Path]:
        fixtures = repository_root.joinpath('harness', 'testkit', 'fixtures', 'pack', 'fallout')
        return (fixtures.joinpath('ledger'), fixtures.joinpath('tests'))

    @pytest.fixture
    def whole(self, roots: Sequence[Path]) -> FalloutReport:
        return weigh_package(roots)

    def test_weights_are_the_hand_worked_ones(self, whole: FalloutReport) -> None:
        assert {weight.function: weight.weight for weight in whole.weights} == HAND_WEIGHED

    def test_the_heaviest_come_first(self, whole: FalloutReport) -> None:
        weights = (weight.weight for weight in whole.weights)
        rising = {
            (first, second) for first, second in itertools.pairwise(weights) if first < second
        }
        assert not rising

    def test_weight_is_the_sum_of_its_line_counts(self, whole: FalloutReport) -> None:
        mismatched = {
            weight.function
            for weight in whole.weights
            if weight.lines + weight.test_lines + weight.support_lines != weight.weight
        }
        assert not mismatched

    def test_scoping_to_a_file_weighs_only_its_functions(self, roots: Sequence[Path]) -> None:
        files = (roots[0].joinpath('report.py'),)
        scoped = weigh_package(roots, files)
        assert {weight.file for weight in scoped.weights} == {'ledger/report.py'}

    def test_the_untested_function_is_listed(self, whole: FalloutReport) -> None:
        assert whole.untested_functions == 1
        assert len(whole.untested) == 1
