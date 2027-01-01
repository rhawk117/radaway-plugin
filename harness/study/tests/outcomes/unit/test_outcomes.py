"""Fix labels follow the experiment README word lists; fixes and churn follow renames."""

from collections import Counter
from types import MappingProxyType
from typing import TYPE_CHECKING

from radaway_core.measures.history.domain import Commit, Rename
from radaway_study.outcomes import check_fix_subject, count_outcomes

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from radaway_study.outcomes import FileOutcome

OLD = 'pkg/old.py'
NEW = 'pkg/new.py'
OTHER = 'pkg/other.py'
THIRD = 'pkg/third.py'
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


def read_measured(
    newest_first: Sequence[Commit], measured: Sequence[str], path: str
) -> FileOutcome:
    outcomes = count_outcomes(newest_first, measured)
    return outcomes[path]


def read_outcome(newest_first: Sequence[Commit], path: str) -> FileOutcome:
    return read_measured(newest_first, (OLD, OTHER), path)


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

    def test_one_commit_adds_at_most_one_fix(self) -> None:
        assert read_outcome(self.fix_touching_both, OLD).fixes == 1


class TestRenameLineage:
    rename = Rename(old=OLD, new=NEW)
    fix_to_recreated_name = (
        build_commit('fix it', {OLD: FIX_LINES}),
        build_commit('recreate', {OLD: LATER_LINES}),
        build_commit('move', {}, (rename,)),
    )
    fix_after_chain = (
        build_commit('fix it', {THIRD: FIX_LINES}),
        build_commit('chain', {}, (rename, Rename(old=NEW, new=THIRD))),
    )
    fix_after_rename_onto_name = (
        build_commit('fix it', {OLD: FIX_LINES}),
        build_commit('move', {}, (Rename(old=OTHER, new=OLD),)),
    )
    fix_to_swapped_names = (
        build_commit('fix it', {OLD: FIX_LINES}),
        build_commit('swap', {}, (rename, Rename(old=NEW, new=OLD))),
    )
    fix_to_swapped_holder = (
        build_commit('fix it', {NEW: FIX_LINES}),
        build_commit('swap', {}, (rename, Rename(old=NEW, new=OLD))),
    )

    def test_a_recreated_old_name_counts_for_no_measured_file(self) -> None:
        assert read_outcome(self.fix_to_recreated_name, OLD).fixes == 0

    def test_a_chain_of_renames_in_one_commit_credits_only_names_held_before(self) -> None:
        assert read_outcome(self.fix_after_chain, OLD).fixes == 0

    def test_a_chain_of_renames_in_one_commit_credits_the_file_holding_the_first_new_name(
        self,
    ) -> None:
        assert read_measured(self.fix_after_chain, (NEW,), NEW).fixes == 1

    def test_a_name_another_file_is_renamed_onto_counts_for_that_file(self) -> None:
        assert read_measured(self.fix_after_rename_onto_name, (OLD,), OLD).fixes == 0

    def test_a_swap_credits_a_fix_to_the_file_that_holds_the_name_now(self) -> None:
        assert read_outcome(self.fix_to_swapped_holder, OLD).fixes == 1

    def test_a_swap_credits_no_fix_to_the_name_the_file_left(self) -> None:
        assert read_outcome(self.fix_to_swapped_names, OLD).fixes == 0
