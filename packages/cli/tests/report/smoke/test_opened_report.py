"""A report opened with a list of instructions to decide and a section recorded from a file."""

from pathlib import Path
from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_cli import main
from radaway_cli.app import ExitCode
from radaway_core.report.schemas import InstructionItem, ReportState

if TYPE_CHECKING:
    from radaway_testkit.repositories import ScratchRepository


def read_state(capsys: pytest.CaptureFixture[str]) -> ReportState:
    printed = capsys.readouterr()
    return msgspec.json.decode(printed.out, type=ReportState)


class TestOpenWithItems:
    item = InstructionItem(
        identifier='I1',
        file='CLAUDE.md',
        line=3,
        heading='Style',
        summary='single quotes',
        apply_to='',
    )

    @pytest.fixture
    def items(self, tmp_path: Path) -> str:
        items = tmp_path.joinpath('items.json')
        items.write_bytes(msgspec.json.encode((self.item,)))
        return str(items)

    @pytest.fixture
    def opened(
        self, scratch_repository: ScratchRepository, items: str, capsys: pytest.CaptureFixture[str]
    ) -> ReportState:
        scratch_repository.create({'CLAUDE.md': '# Style\n\n- single quotes\n'})
        root = str(scratch_repository.root)
        identity = ('--kind', 'linter', '--title', 'instructions')
        main(('report', 'open', root, *identity, '--require', 'plan', '--items', items))
        return read_state(capsys)

    @pytest.fixture
    def opened_folder(self, opened: ReportState) -> str:
        return str(Path(opened.report).parent)

    @pytest.fixture
    def plan(self, tmp_path: Path) -> str:
        plan = tmp_path.joinpath('plan.md')
        plan.write_text('| item | route |\n|---|---|\n| I1 | linter |\n', encoding='utf-8')
        return str(plan)

    def test_every_item_starts_pending(self, opened: ReportState) -> None:
        [pending] = opened.findings['pending']
        assert pending == 'I1'

    def test_a_section_recorded_from_a_file_fills_the_requirement(
        self, opened_folder: str, plan: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(('report', 'record', opened_folder, 'plan', '--file', plan))
        state = read_state(capsys)
        assert code == ExitCode.PASSED
        assert not state.sections_missing

    def test_an_undecided_item_blocks_sign_off(
        self, opened_folder: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(('report', 'verify', opened_folder))
        state = read_state(capsys)
        assert code == ExitCode.FAILED
        assert 'I1 is still pending: decide it' in state.problems
