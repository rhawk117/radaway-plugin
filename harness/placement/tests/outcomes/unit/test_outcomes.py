"""Fix labels follow the README word lists, and fixes and churn follow files through renames."""

from collections import Counter
from typing import TYPE_CHECKING

from radaway_history.domain import Commit, Rename
from radaway_placement.outcomes import check_fix_subject, count_outcomes

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_placement.outcomes import FileOutcome

OLD = 'pkg/old.py'
NEW = 'pkg/new.py'
OTHER = 'pkg/other.py'
FIX_LINES = 5
LATER_LINES = 6
WHOLE_FILE = 9
RENAME_EDIT = 2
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
    'Fix flaky test',
    'fix the Type  Hints',
    'add a feature',
    'fix lint',
    'non-fix cleanup',
)


def build_commit(subject: str, lines: dict[str, int], renames: Sequence[Rename] = ()) -> Commit:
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
    def test_an_untouched_file_has_zero_fixes(self) -> None:
        outcome = read_outcome((build_commit('fix it', {NEW: FIX_LINES}),), OTHER)
        assert outcome.fixes == 0

    def test_an_untouched_file_has_zero_churn(self) -> None:
        outcome = read_outcome((build_commit('fix it', {NEW: FIX_LINES}),), OTHER)
        assert outcome.churn == 0

    def test_an_untouched_file_keeps_its_name(self) -> None:
        outcome = read_outcome((build_commit('fix it', {NEW: FIX_LINES}),), OTHER)
        assert outcome.last_name == OTHER

    def test_only_fix_commits_add_fixes_but_every_commit_adds_churn(self) -> None:
        commits = (
            build_commit('fix it', {OLD: FIX_LINES}),
            build_commit('add', {OLD: LATER_LINES}),
        )
        outcome = read_outcome(commits, OLD)
        assert outcome.fixes == 1
        assert outcome.churn == FIX_LINES + LATER_LINES


class TestRenames:
    def test_a_pure_rename_adds_no_churn(self) -> None:
        rename = Rename(old=OLD, new=NEW)
        commits = (build_commit('fix move', {OLD: WHOLE_FILE, NEW: WHOLE_FILE}, (rename,)),)
        assert read_outcome(commits, OLD).churn == 0

    def test_a_pure_rename_adds_no_fix(self) -> None:
        rename = Rename(old=OLD, new=NEW)
        commits = (build_commit('fix move', {OLD: WHOLE_FILE, NEW: WHOLE_FILE}, (rename,)),)
        assert read_outcome(commits, OLD).fixes == 0

    def test_a_rename_moves_the_last_name(self) -> None:
        rename = Rename(old=OLD, new=NEW)
        commits = (build_commit('move', {OLD: WHOLE_FILE, NEW: WHOLE_FILE}, (rename,)),)
        assert read_outcome(commits, OLD).last_name == NEW

    def test_a_rename_counts_its_own_lines_not_the_whole_file_entries(self) -> None:
        rename = Rename(old=OLD, new=NEW, lines=RENAME_EDIT)
        commits = (build_commit('fix move', {OLD: WHOLE_FILE, NEW: WHOLE_FILE}, (rename,)),)
        outcome = read_outcome(commits, OLD)
        assert outcome.churn == RENAME_EDIT
        assert outcome.fixes == 1

    def test_a_fix_after_the_rename_counts_for_the_measured_name(self) -> None:
        rename = Rename(old=OLD, new=NEW)
        newest_first = (
            build_commit('fix it', {NEW: FIX_LINES}),
            build_commit('move', {}, (rename,)),
        )
        outcome = read_outcome(newest_first, OLD)
        assert outcome.fixes == 1
        assert outcome.churn == FIX_LINES
        assert outcome.last_name == NEW

    def test_the_old_name_still_counts_after_the_rename(self) -> None:
        rename = Rename(old=OLD, new=NEW)
        newest_first = (
            build_commit('fix it', {OLD: FIX_LINES}),
            build_commit('move', {}, (rename,)),
        )
        assert read_outcome(newest_first, OLD).fixes == 1

    def test_one_commit_adds_at_most_one_fix(self) -> None:
        rename = Rename(old=OLD, new=NEW, lines=1)
        lines = {OLD: FIX_LINES, NEW: FIX_LINES}
        assert read_outcome((build_commit('fix it', lines, (rename,)),), OLD).fixes == 1
