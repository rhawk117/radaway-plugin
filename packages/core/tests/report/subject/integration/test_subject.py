"""A package and a tests folder that share one name, as in src/shop and tests/shop."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.rules.scan import RuleScanner
from radaway_core.report.repository import open_repository
from radaway_core.report.services.evidence import gather_evidence
from radaway_core.report.services.subject import Subject

if TYPE_CHECKING:
    from radaway_testkit.repositories import ScratchRepository


class TestFoldersWithOneName:
    code = 'def read_total(prices):\n    return sum(prices)\n'
    test_code = (
        'from shop.totals import read_total\n\n\n'
        'def test_total():\n    assert read_total([1, 2]) == 3\n'
    )

    @pytest.fixture
    def subject(self, scratch_repository: ScratchRepository) -> Subject:
        scratch_repository.create({
            'src/shop/totals.py': self.code,
            'tests/shop/test_totals.py': self.test_code,
        })
        root = scratch_repository.root
        return Subject(
            repository=open_repository(root),
            scanner=RuleScanner(),
            package=root.joinpath('src', 'shop'),
            tests=root.joinpath('tests', 'shop'),
            base='HEAD',
        )

    def test_a_function_is_weighed_in_the_file_that_holds_it(self, subject: Subject) -> None:
        [weight] = gather_evidence(subject, ('src/shop/totals.py',)).weights
        assert weight.file == 'src/shop/totals.py'
        assert weight.direct_tests == 1
