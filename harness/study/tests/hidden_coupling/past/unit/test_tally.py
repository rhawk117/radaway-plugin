"""A file's past commits and partners are tallied from commits read newest first."""

import itertools
from collections import Counter
from typing import TYPE_CHECKING

import pytest
from radaway_core.measures.history.domain import Commit, Rename
from radaway_study.hidden_coupling.past import PartnerOptions, tally_past

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from radaway_study.hidden_coupling.past import Past

TOGETHER = 3
TWICE = 2
WIDEST = 12
PAIR = ('a.py', 'b.py')
MOVED_PAIR = ('new.py', 'b.py')
OLD_AND_NEW = ('old.py', 'new.py')
RENAMED = Rename(old='old.py', new='new.py', lines=TWICE)
PURE = Rename(old='old.py', new='new.py')
SWAP = (
    Rename(old='a.py', new='b.py', lines=TWICE),
    Rename(old='b.py', new='a.py', lines=TWICE),
)


def make_commit(files: Iterable[str], renames: Sequence[Rename] = ()) -> Commit:
    names = tuple(files)
    lines = Counter(dict.fromkeys(names, 1))
    return Commit(files=names, lines=lines, renames=renames)


def make_wide_commit(width: int, renames: Sequence[Rename] = ()) -> Commit:
    padding = (f'extra{number}.py' for number in range(width - len(PAIR)))
    return make_commit(itertools.chain(PAIR, padding), renames)


def make_partners(first: str, second: str, together: int) -> Mapping[str, Mapping[str, int]]:
    return {first: {second: together}, second: {first: together}}


def tally_measured(commits: Sequence[Commit], paths: Sequence[str]) -> Past:
    return tally_past(commits, paths)


class TestPartners:
    def test_three_shared_commits_make_partners(self) -> None:
        past = tally_measured((make_commit(PAIR),) * TOGETHER, PAIR)

        assert past.shared == make_partners('a.py', 'b.py', TOGETHER)

    def test_two_shared_commits_do_not(self) -> None:
        past = tally_measured((make_commit(PAIR),) * TWICE, PAIR)

        assert not past.shared

    def test_the_threshold_is_an_option(self) -> None:
        options = PartnerOptions(min_together=TWICE)
        past = tally_past((make_commit(PAIR),) * TWICE, PAIR, options)

        assert past.shared == make_partners('a.py', 'b.py', TWICE)

    def test_a_file_never_changed_has_no_commits(self) -> None:
        past = tally_measured((make_commit(['a.py']),), PAIR)

        assert past.commits == {'a.py': 1, 'b.py': 0}

    def test_a_file_that_is_not_measured_is_no_partner(self) -> None:
        past = tally_measured((make_commit(['a.py', 'other.py']),) * TOGETHER, ['a.py'])

        assert not past.shared


class TestWideCommits:
    def test_a_commit_over_twelve_files_makes_no_partners(self) -> None:
        past = tally_measured((make_wide_commit(WIDEST + 1),) * TOGETHER, PAIR)

        assert not past.shared

    def test_a_commit_over_twelve_files_still_counts_as_a_commit(self) -> None:
        past = tally_measured((make_wide_commit(WIDEST + 1),) * TOGETHER, PAIR)

        assert past.commits == {'a.py': TOGETHER, 'b.py': TOGETHER}

    def test_twelve_files_still_make_partners(self) -> None:
        past = tally_measured((make_wide_commit(WIDEST),) * TOGETHER, PAIR)

        assert past.shared == make_partners('a.py', 'b.py', TOGETHER)

    def test_the_width_is_an_option(self) -> None:
        options = PartnerOptions(widest_commit=WIDEST + 1)
        past = tally_past((make_wide_commit(WIDEST + 1),) * TOGETHER, PAIR, options)

        assert past.shared == make_partners('a.py', 'b.py', TOGETHER)

    def test_a_renamed_file_counts_once_toward_twelve(self) -> None:
        rename = Rename(old='was.py', new='a.py', lines=TWICE)
        padding = (f'extra{number}.py' for number in range(WIDEST - len(PAIR)))
        moved = make_commit(itertools.chain(['was.py'], PAIR, padding), (rename,))
        older = make_commit(['was.py', 'b.py'])
        past = tally_measured((moved, older, older), PAIR)

        assert past.shared == make_partners('a.py', 'b.py', TOGETHER)


class TestRenames:
    def test_commits_under_the_old_name_count_for_the_new_one(self) -> None:
        moved = make_commit(OLD_AND_NEW, (RENAMED,))
        commits = (make_commit(['new.py']), moved, make_commit(['old.py']))

        assert tally_measured(commits, ['new.py']).commits == {'new.py': TOGETHER}

    def test_partners_under_the_old_name_count_for_the_new_one(self) -> None:
        moved = make_commit(OLD_AND_NEW, (RENAMED,))
        older = make_commit(['old.py', 'b.py'])
        commits = (make_commit(MOVED_PAIR), moved, older, older)
        past = tally_measured(commits, MOVED_PAIR)

        assert past.shared == make_partners('new.py', 'b.py', TOGETHER)

    def test_a_rename_without_a_changed_line_is_no_change(self) -> None:
        moved = make_commit(OLD_AND_NEW, (PURE,))
        commits = (make_commit(['new.py']), moved, make_commit(['old.py']))

        assert tally_measured(commits, ['new.py']).commits == {'new.py': TWICE}

    def test_a_pure_rename_counts_toward_twelve(self) -> None:
        padding = (f'extra{number}.py' for number in range(WIDEST - len(PAIR)))
        files = itertools.chain(OLD_AND_NEW, PAIR, padding)
        past = tally_measured((make_commit(files, (PURE,)),) * TOGETHER, PAIR)

        assert not past.shared

    def test_a_pure_rename_within_twelve_still_leaves_partners(self) -> None:
        room = WIDEST - len(PAIR) - 1
        padding = (f'extra{number}.py' for number in range(room))
        files = itertools.chain(OLD_AND_NEW, PAIR, padding)
        past = tally_measured((make_commit(files, (PURE,)),) * TOGETHER, PAIR)

        assert past.shared == make_partners('a.py', 'b.py', TOGETHER)

    def test_the_new_name_means_another_file_before_the_rename(self) -> None:
        moved = make_commit(OLD_AND_NEW, (RENAMED,))
        past = tally_measured((moved, make_commit(['new.py'])), ['new.py'])

        assert past.commits == {'new.py': 1}

    def test_two_renames_in_one_commit_may_swap_names(self) -> None:
        commits = (make_commit(PAIR, SWAP), make_commit(['a.py']))

        assert tally_measured(commits, PAIR).commits == {'a.py': 1, 'b.py': TWICE}

    @pytest.mark.regression
    def test_a_path_renamed_away_has_no_history_before_the_rename(self) -> None:
        away = Rename(old='a.py', new='z.py', lines=TWICE)
        commits = (
            make_commit(['a.py']),
            make_commit(['a.py', 'z.py'], (away,)),
            make_commit(['a.py']),
        )

        assert tally_measured(commits, ['a.py']).commits == {'a.py': 1}
