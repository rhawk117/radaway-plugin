"""The past is read from a real repository, between the first commit and the measured one."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest
from radaway_hidden_coupling.past import read_past
from radaway_history.domain import CommitRange
from radaway_testkit.repositories import IDENTITY, ScratchRepository

if TYPE_CHECKING:
    from pathlib import Path

LINE_COUNT = 40
BODY = ''.join(f'value_{number} = {number}\n' for number in range(LINE_COUNT))
EDITS = 2
TOGETHER = 3
PAIR = ('new.py', 'b.py')
TRIO = ('seed.py', 'a.py', 'c.py')


@dataclass(frozen=True, slots=True, kw_only=True)
class Measured:
    repository: ScratchRepository
    first: str
    measured: str

    @property
    def span(self) -> CommitRange:
        return CommitRange(base=self.first, tip=self.measured)


def commit_pair_edit(repository: ScratchRepository, number: int) -> None:
    repository.commit_files({'old.py': f'{BODY}x = {number}\n', 'b.py': f'b = {number}\n'})


@pytest.fixture
def renamed_history(tmp_path: Path) -> Measured:
    repository = ScratchRepository(root=tmp_path)
    repository.create({'seed.py': BODY})
    first = repository.read_head()
    for number in range(EDITS):
        commit_pair_edit(repository, number)

    repository.runner.run('git', 'mv', 'old.py', 'new.py')
    repository.commit_files({'new.py': f'{BODY}x = 9\n', 'b.py': 'b = 9\n'})
    measured = repository.read_head()
    commit_pair_edit(repository, EDITS + 1)
    return Measured(repository=repository, first=first, measured=measured)


@pytest.fixture
def merged_history(tmp_path: Path) -> Measured:
    repository = ScratchRepository(root=tmp_path)
    repository.create({'seed.py': BODY})
    first = repository.read_head()
    repository.runner.run('git', 'checkout', '-q', '-b', 'side')
    repository.commit_files({'a.py': 'a = 1\n'})
    repository.runner.run('git', 'checkout', '-q', 'main')
    repository.commit_files({'c.py': 'c = 1\n'})
    repository.runner.run('git', *IDENTITY, 'merge', '-q', '--no-ff', '-m', 'merge', 'side')
    return Measured(repository=repository, first=first, measured=repository.read_head())


class TestReadPast:
    def test_a_renamed_file_keeps_its_commits(self, renamed_history: Measured) -> None:
        past = read_past(renamed_history.repository.root, renamed_history.span, PAIR)

        assert past.commits == {'new.py': TOGETHER, 'b.py': TOGETHER}

    def test_a_renamed_file_keeps_its_partners(self, renamed_history: Measured) -> None:
        past = read_past(renamed_history.repository.root, renamed_history.span, PAIR)

        assert past.shared == {'new.py': {'b.py': TOGETHER}, 'b.py': {'new.py': TOGETHER}}

    def test_the_first_commit_is_left_out(self, merged_history: Measured) -> None:
        past = read_past(merged_history.repository.root, merged_history.span, TRIO)

        assert past.commits['seed.py'] == 0

    def test_a_merge_is_left_out(self, merged_history: Measured) -> None:
        past = read_past(merged_history.repository.root, merged_history.span, TRIO)

        assert past.commits == {'seed.py': 0, 'a.py': 1, 'c.py': 1}
