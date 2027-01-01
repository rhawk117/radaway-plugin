"""The report command line from judgement to sign-off, in a real git repository."""

import fnmatch
from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_cli import main
from radaway_cli.app import ExitCode
from radaway_core.report.schemas import ReportState
from radaway_testkit.scratch import BASE_FILES, NONE_ON_FAILURE

if TYPE_CHECKING:
    from radaway_core.report.domain import Report
    from radaway_testkit.repositories import ScratchRepository

CORRECTNESS_ROW = '| read_price | blank | - | left: known |'


def read_state(capsys: pytest.CaptureFixture[str]) -> ReportState:
    printed = capsys.readouterr()
    return msgspec.json.decode(printed.out, type=ReportState)


def expect_sign_off(folder: str, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(('report', 'verify', folder))
    state = read_state(capsys)
    assert code == ExitCode.PASSED
    assert not state.problems


class TestJudgement:
    def test_the_new_failure_as_none_is_pending(self, judged_state: ReportState) -> None:
        assert judged_state.findings['pending']

    def test_the_new_failure_as_none_is_yours(self, judged_report: Report) -> None:
        owners = {finding.kind: finding.owner for finding in judged_report.findings}
        assert owners['flow-failure-as-none'] == 'yours'

    @pytest.mark.usefixtures('judged_state')
    def test_everything_radaway_writes_is_excluded_from_git(
        self, changed_repository: ScratchRepository
    ) -> None:
        exclude = changed_repository.root.joinpath('.git', 'info', 'exclude')
        lines = exclude.read_text(encoding='utf-8').splitlines()
        assert set(fnmatch.filter(lines, '*radaway*')) == {'.radaway/', '.claude/radaway/local/'}

    def test_the_state_names_the_markdown_report(self, judged_state: ReportState) -> None:
        assert judged_state.report.endswith('report.md')


class TestSignOff:
    @pytest.fixture
    def decided_folder(
        self, judged_state: ReportState, judged_folder: str, capsys: pytest.CaptureFixture[str]
    ) -> str:
        pending = judged_state.findings['pending']
        main((
            'report',
            'decide',
            judged_folder,
            *pending,
            '--status',
            'declined',
            '--note',
            'later',
        ))
        main(('report', 'record', judged_folder, 'correctness', '--text', CORRECTNESS_ROW))
        capsys.readouterr()
        return judged_folder

    def test_verify_refuses_until_everything_is_decided(
        self, judged_folder: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(('report', 'verify', judged_folder))
        state = read_state(capsys)
        assert code == ExitCode.FAILED
        assert state.problems

    def test_a_report_signs_off_once_every_finding_is_decided(
        self, decided_folder: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        expect_sign_off(decided_folder, capsys)


class TestFixes:
    raising = """
        def add_prices(prices: list[int]) -> int:
            return sum(prices)


        def read_price(text: str) -> int:
            return int(text)
        """

    @pytest.fixture
    def fixed_folder(
        self, judged_state: ReportState, judged_folder: str, capsys: pytest.CaptureFixture[str]
    ) -> str:
        pending = judged_state.findings['pending']
        fix = ('--status', 'fixed', '--note', 'raised', '--gate', 'true')
        main(('report', 'decide', judged_folder, *pending, *fix))
        main(('report', 'record', judged_folder, 'correctness', '--text', CORRECTNESS_ROW))
        capsys.readouterr()
        return judged_folder

    @pytest.fixture
    def repaired_folder(
        self,
        fixed_folder: str,
        changed_repository: ScratchRepository,
    ) -> str:
        changed_repository.write_files({'pkg/totals.py': self.raising})
        return fixed_folder

    def test_a_fix_that_still_fires_is_caught(
        self, fixed_folder: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(('report', 'verify', fixed_folder))
        state = read_state(capsys)
        assert code == ExitCode.FAILED
        assert fnmatch.filter(state.problems, '*still fires*')

    def test_a_real_fix_signs_off(
        self, repaired_folder: str, capsys: pytest.CaptureFixture[str]
    ) -> None:
        expect_sign_off(repaired_folder, capsys)

    def test_a_fix_found_wanting_signs_off_once_it_is_real(
        self,
        fixed_folder: str,
        changed_repository: ScratchRepository,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        main(('report', 'verify', fixed_folder))
        capsys.readouterr()
        changed_repository.write_files({'pkg/totals.py': self.raising})
        expect_sign_off(fixed_folder, capsys)


class TestSurvey:
    @pytest.fixture
    def surveyed(
        self, scratch_repository: ScratchRepository, capsys: pytest.CaptureFixture[str]
    ) -> ReportState:
        scratch_repository.create({**BASE_FILES, **NONE_ON_FAILURE})
        root = str(scratch_repository.root)
        folders = ('--package', f'{root}/pkg', '--tests', f'{root}/tests')
        main(('report', 'open', root, '--kind', 'survey', *folders))
        return read_state(capsys)

    def test_a_survey_starts_with_every_finding_left_for_the_user(
        self, surveyed: ReportState
    ) -> None:
        assert 'E1' in surveyed.findings['left']
        assert not surveyed.findings['pending']

    def test_a_survey_needs_a_plan_before_it_signs_off(self, surveyed: ReportState) -> None:
        [missing] = surveyed.sections_missing
        assert missing == 'plan'
