"""Hotspots rank files by commits; couplings need three shared commits and skip wide sweeps."""

from collections import Counter

import pytest
from radaway_history.domain import Commit, History, RankingOptions


def create_commit(*files: str) -> Commit:
    return Commit(files=tuple(sorted(files)), lines=Counter(dict.fromkeys(files, 10)))


class TestHistory:
    options = RankingOptions(top=5, widest_commit=3)

    @pytest.fixture
    def history(self) -> History:
        paired = [create_commit('a.py', 'b.py') for _ in range(3)]
        sweep = create_commit('a.py', 'c.py', 'd.py', 'e.py')
        return History(
            commits=[*paired, create_commit('a.py'), create_commit('c.py', 'd.py'), sweep]
        )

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
        touching = {pair for pair in pairs if 'e.py' in {pair.first, pair.second}}
        assert not touching

    def test_commits_read_counts_every_commit(self, history: History) -> None:
        assert history.build_report(self.options).commits_read == 6
