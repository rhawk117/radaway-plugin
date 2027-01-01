"""Hotspots rank files by commits; couplings need three shared commits and skip wide sweeps."""

import itertools
import operator
from collections import Counter

import pytest
from radaway_core.measures.history.domain import Commit, History, RankingOptions

LINES_PER_FILE = 10
PAIRED_FILES = operator.attrgetter('first', 'second')


def create_commit(*files: str) -> Commit:
    lines = dict.fromkeys(files, LINES_PER_FILE)
    return Commit(files=files, lines=Counter(lines))


class TestHistory:
    options = RankingOptions(top=5, widest_commit=3)
    swept = 'e.py'

    @pytest.fixture
    def history(self) -> History:
        paired = create_commit('a.py', 'b.py')
        alone = create_commit('a.py')
        unrelated = create_commit('c.py', 'd.py')
        sweep = create_commit('a.py', 'c.py', 'd.py', self.swept)
        return History(commits=(paired, paired, paired, alone, unrelated, sweep))

    def test_the_most_touched_file_is_the_top_hotspot(self, history: History) -> None:
        top, *_ = history.build_report(self.options).hotspots
        assert top.file == 'a.py'
        assert top.commits == 5
        assert top.lines_changed == 50

    def test_files_changed_together_three_times_are_coupled(self, history: History) -> None:
        [coupling] = history.build_report(self.options).co_change
        first, second = coupling.pair
        assert first == 'a.py'
        assert second == 'b.py'
        assert coupling.together == 3

    def test_the_ratio_is_shared_commits_over_the_rarer_file(self, history: History) -> None:
        [coupling] = history.build_report(self.options).co_change
        assert coupling.ratio == 1.0

    def test_a_commit_wider_than_the_limit_is_left_out_of_pairs(self, history: History) -> None:
        pairs = history.count_pairs(self.options.widest_commit)
        paired = itertools.chain.from_iterable(map(PAIRED_FILES, pairs))
        assert self.swept not in set(paired)

    def test_a_top_of_zero_keeps_every_file(self, history: History) -> None:
        hotspots = history.build_report(RankingOptions(top=0)).hotspots
        assert {hotspot.file for hotspot in hotspots} == {'a.py', 'b.py', 'c.py', 'd.py', 'e.py'}

    def test_commits_read_counts_every_commit(self, history: History) -> None:
        assert history.build_report(self.options).commits_read == 6
