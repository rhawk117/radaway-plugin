"""The report command line from judgement to sign-off, in a real git repository."""

import json
from pathlib import Path
from typing import Any

import pytest
from radaway_core.cli import EXIT_FAILED, EXIT_OK
from radaway_report import main
from radaway_testkit.repositories import ScratchRepository
from radaway_testkit.scratch import BASE_FILES, NONE_ON_FAILURE

type State = dict[str, Any]


class TestReportFlow:
    @pytest.fixture
    def repository(self, tmp_path: Path) -> ScratchRepository:
        repository = ScratchRepository(root=tmp_path).create(BASE_FILES)
        repository.write_files(NONE_ON_FAILURE)
        return repository

    @pytest.fixture
    def judged(self, repository: ScratchRepository, capsys: pytest.CaptureFixture[str]) -> State:
        root = repository.root
        main([
            'judge',
            str(root),
            '--package',
            str(root.joinpath('pkg')),
            '--tests',
            str(root.joinpath('tests')),
        ])
        return json.loads(capsys.readouterr().out)

    def run_state(self, argv: list[str], capsys: pytest.CaptureFixture[str]) -> tuple[int, State]:
        code = main(argv)
        return code, json.loads(capsys.readouterr().out)

    def test_the_new_failure_as_none_is_yours_and_pending(self, judged: State) -> None:
        assert judged['findings']['pending']

    def test_reports_and_personal_settings_are_excluded_from_git(
        self, repository: ScratchRepository, judged: State
    ) -> None:
        exclude = repository.root.joinpath('.git', 'info', 'exclude').read_text(encoding='utf-8')
        listed = {line for line in exclude.splitlines() if 'radaway' in line}
        assert listed == {'.radaway/', '.claude/radaway/local/'}
        assert judged['report'].endswith('report.md')

    def test_verify_refuses_until_everything_is_decided(
        self, judged: State, capsys: pytest.CaptureFixture[str]
    ) -> None:
        folder = str(Path(judged['report']).parent)
        code, state = self.run_state(['verify', folder], capsys)
        assert code == EXIT_FAILED
        assert state['problems']

    def test_a_decided_and_recorded_report_signs_off(
        self, judged: State, capsys: pytest.CaptureFixture[str]
    ) -> None:
        folder = str(Path(judged['report']).parent)
        main([
            'decide',
            folder,
            *judged['findings']['pending'],
            '--status',
            'declined',
            '--note',
            'later',
        ])
        main([
            'record',
            folder,
            'correctness',
            '--text',
            '| read_price | blank | - | left: known |',
        ])
        capsys.readouterr()
        code, state = self.run_state(['verify', folder], capsys)
        assert code == EXIT_OK
        assert not state['problems']
