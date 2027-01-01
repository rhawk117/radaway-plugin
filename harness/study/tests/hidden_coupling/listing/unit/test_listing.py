"""The listing keeps the five hidden pairs that share the most commits, each pair once."""

from pathlib import PurePosixPath
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from radaway_core.source.domain import Corpus
from radaway_study.files import PackageFacts
from radaway_study.hidden_coupling.formulas import ImportMap
from radaway_study.hidden_coupling.listing import LISTING_SIZE, build_pair_listing
from radaway_study.hidden_coupling.past import Past, pick_partners
from radaway_study.hidden_coupling.rows import CouplingRows
from radaway_study.packages import StudyPackage

if TYPE_CHECKING:
    from radaway_study.hidden_coupling.listing import ListedPair

MEASURED = 'a' * 40
SHARED = MappingProxyType({
    ('a.py', 'b.py'): 9,
    ('a.py', 'c.py'): 7,
    ('b.py', 'c.py'): 7,
    ('c.py', 'd.py'): 7,
    ('d.py', 'e.py'): 4,
    ('e.py', 'f.py'): 3,
    ('a.py', 'f.py'): 3,
    ('b.py', 'f.py'): 12,
})
MIN_TOGETHER = 1
PAST_COMMITS = 20
VISIBLE = ('b.py', 'f.py')
CHAIN = ('a.py', 'c.py')


def build_past() -> Past:
    shared = pick_partners(SHARED, MIN_TOGETHER)
    return Past(commits=dict.fromkeys(shared, PAST_COMMITS), shared=shared)


def build_imports() -> ImportMap:
    first, second = VISIBLE
    chain_first, chain_second = CHAIN
    direct = {first: (second,), second: (first,)}
    reachable = {chain_first: (chain_second,), chain_second: (chain_first,)}
    return ImportMap(direct=direct, reachable=reachable)


def name_pair(pair: ListedPair) -> str:
    return f'{pair.first} {pair.second}'


def list_names(rows: CouplingRows) -> set[str]:
    listing = build_pair_listing(rows)
    return set(map(name_pair, listing.pairs))


@pytest.fixture(scope='module')
def made_up_rows() -> CouplingRows:
    package = StudyPackage(
        name='made-up', folder=PurePosixPath('src'), measured=MEASURED, counted_until=MEASURED
    )
    facts = PackageFacts(package=package, corpus=Corpus())
    return CouplingRows(facts=facts, past=build_past(), imports=build_imports())


class TestPairListing:
    def test_the_listing_keeps_at_most_five_pairs(self, made_up_rows: CouplingRows) -> None:
        assert len(build_pair_listing(made_up_rows).pairs) == LISTING_SIZE

    def test_a_pair_that_imports_directly_is_left_out(self, made_up_rows: CouplingRows) -> None:
        names = list_names(made_up_rows)

        assert 'b.py f.py' not in names

    def test_each_pair_is_listed_once(self, made_up_rows: CouplingRows) -> None:
        names = list_names(made_up_rows)

        assert len(names) == LISTING_SIZE

    def test_the_most_shared_pair_comes_first(self, made_up_rows: CouplingRows) -> None:
        first, *_ = build_pair_listing(made_up_rows).pairs

        assert name_pair(first) == 'a.py b.py'
        assert first.together == SHARED[('a.py', 'b.py')]

    def test_pairs_with_equal_shared_commits_come_in_path_order(
        self, made_up_rows: CouplingRows
    ) -> None:
        _, second, third, fourth, _ = build_pair_listing(made_up_rows).pairs

        assert name_pair(second) == 'a.py c.py'
        assert name_pair(third) == 'b.py c.py'
        assert name_pair(fourth) == 'c.py d.py'

    def test_the_weakest_listed_pair_is_the_one_with_fewer_shared_commits(
        self, made_up_rows: CouplingRows
    ) -> None:
        *_, last = build_pair_listing(made_up_rows).pairs

        assert name_pair(last) == 'd.py e.py'

    def test_a_pair_joined_by_a_chain_of_imports_says_so(self, made_up_rows: CouplingRows) -> None:
        listing = build_pair_listing(made_up_rows)
        by_name = {name_pair(pair): pair for pair in listing.pairs}

        assert by_name['a.py c.py'].joined
        assert not by_name['a.py b.py'].joined

    def test_the_listing_names_its_package(self, made_up_rows: CouplingRows) -> None:
        assert build_pair_listing(made_up_rows).package.name == 'made-up'
