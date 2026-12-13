"""Fix labels follow the README word lists, and fixes and churn follow files through renames."""

from collections import Counter
from types import MappingProxyType
from typing import TYPE_CHECKING

from radaway_history.domain import Commit, Rename
from radaway_placement.outcomes import check_fix_subject, count_outcomes

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from radaway_placement.outcomes import FileOutcome

OLD = 'pkg/old.py'
NEW = 'pkg/new.py'
OTHER = 'pkg/other.py'
FIX_LINES = 5
LATER_LINES = 6
WHOLE_FILE = 9
RENAME_EDIT = 2
WHOLE_MOVE = MappingProxyType({OLD: WHOLE_FILE, NEW: WHOLE_FILE})
LABELLED = (
    'Fix the parser',
    'FIXES crash',
    'bug in loader',
    'Revert "add cache"',
    'bug-fix for loader',
    'Fixes #12',
)
UNLABELLED = (
    'prefix names',
    'run ruff --fix',
    'run tool --fix',
    'Fix flaky test',
    'fix the Type  Hints',
    'add a feature',
    'fix lint',
    'non-fix cleanup',
)


def build_commit(subject: str, lines: Mapping[str, int], renames: Sequence[Rename] = ()) -> Commit:
    return Commit(files=tuple(lines), lines=Counter(lines), subject=subject, renames=renames)


def read_outcome(newest_first: Sequence[Commit], path: str) -> FileOutcome:
    outcomes = count_outcomes(newest_first, (OLD, OTHER))
    return outcomes[path]


class TestFixSubject:
    def test_whole_words_label_a_fix(self) -> None:
        missed = {subject for subject in LABELLED if not check_fix_subject(subject)}
        assert not missed

    def test_other_words_label_no_fix(self) -> None:
        wrong = {subject for subject in UNLABELLED if check_fix_subject(subject)}
        assert not wrong


class TestCounting:
    fixed_elsewhere = (build_commit('fix it', {NEW: FIX_LINES}),)
    fix_then_add = (
        build_commit('fix it', {OLD: FIX_LINES}),
        build_commit('add', {OLD: LATER_LINES}),
    )

    def test_an_untouched_file_has_zero_fixes(self) -> None:
        assert read_outcome(self.fixed_elsewhere, OTHER).fixes == 0

    def test_an_untouched_file_has_zero_churn(self) -> None:
        assert read_outcome(self.fixed_elsewhere, OTHER).churn == 0

    def test_an_untouched_file_keeps_its_name(self) -> None:
        assert read_outcome(self.fixed_elsewhere, OTHER).last_name == OTHER

    def test_only_fix_commits_add_fixes(self) -> None:
        assert read_outcome(self.fix_then_add, OLD).fixes == 1

    def test_every_commit_adds_churn(self) -> None:
        assert read_outcome(self.fix_then_add, OLD).churn == FIX_LINES + LATER_LINES


class TestRenames:
    rename = Rename(old=OLD, new=NEW)
    fix_move = (build_commit('fix move', WHOLE_MOVE, (rename,)),)
    plain_move = (build_commit('move', WHOLE_MOVE, (rename,)),)
    edited_move = (
        build_commit('fix move', WHOLE_MOVE, (Rename(old=OLD, new=NEW, lines=RENAME_EDIT),)),
    )
    fix_after_move = (
        build_commit('fix it', {NEW: FIX_LINES}),
        build_commit('move', {}, (rename,)),
    )
    fix_to_old_name_after_move = (
        build_commit('fix it', {OLD: FIX_LINES}),
        build_commit('move', {}, (rename,)),
    )
    fix_touching_both = (
        build_commit(
            'fix it', {OLD: FIX_LINES, NEW: FIX_LINES}, (Rename(old=OLD, new=NEW, lines=1),)
        ),
    )

    def test_a_pure_rename_adds_no_churn(self) -> None:
        assert read_outcome(self.fix_move, OLD).churn == 0

    def test_a_pure_rename_adds_no_fix(self) -> None:
        assert read_outcome(self.fix_move, OLD).fixes == 0

    def test_a_rename_moves_the_last_name(self) -> None:
        assert read_outcome(self.plain_move, OLD).last_name == NEW

    def test_a_rename_counts_its_own_lines_not_the_whole_file_entries(self) -> None:
        assert read_outcome(self.edited_move, OLD).churn == RENAME_EDIT

    def test_a_rename_with_edited_lines_counts_as_a_fix(self) -> None:
        assert read_outcome(self.edited_move, OLD).fixes == 1

    def test_a_fix_after_the_rename_counts_for_the_measured_name(self) -> None:
        assert read_outcome(self.fix_after_move, OLD).fixes == 1

    def test_the_churn_after_the_rename_counts_for_the_measured_name(self) -> None:
        assert read_outcome(self.fix_after_move, OLD).churn == FIX_LINES

    def test_the_last_name_follows_the_rename_for_a_later_fix(self) -> None:
        assert read_outcome(self.fix_after_move, OLD).last_name == NEW

    def test_the_old_name_still_counts_after_the_rename(self) -> None:
        assert read_outcome(self.fix_to_old_name_after_move, OLD).fixes == 1

    def test_one_commit_adds_at_most_one_fix(self) -> None:
        assert read_outcome(self.fix_touching_both, OLD).fixes == 1
