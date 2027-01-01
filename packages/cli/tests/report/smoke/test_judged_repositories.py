"""Judging packages in unusual repositories, and the one-line refusals where none can be read."""

from typing import TYPE_CHECKING

import pytest
from radaway_cli import main
from radaway_cli.app import ExitCode
from radaway_testkit.scratch import BASE_FILES, NONE_ON_FAILURE

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_core.report.domain import Report
    from radaway_testkit.repositories import ScratchRepository


class TestUntrackedModule:
    @pytest.fixture
    def changed_repository(self, scratch_repository: ScratchRepository) -> ScratchRepository:
        scratch_repository.create(BASE_FILES)
        scratch_repository.write_files({'pkg/prices.py': NONE_ON_FAILURE['pkg/totals.py']})
        return scratch_repository

    def test_a_new_untracked_module_is_judged_as_yours(self, judged_report: Report) -> None:
        owners = {finding.file: finding.owner for finding in judged_report.findings}
        assert owners['pkg/prices.py'] == 'yours'


class TestPackageWithoutTests:
    @pytest.fixture
    def changed_repository(self, scratch_repository: ScratchRepository) -> ScratchRepository:
        scratch_repository.create({'pkg/totals.py': BASE_FILES['pkg/totals.py']})
        scratch_repository.write_files(NONE_ON_FAILURE)
        return scratch_repository

    @pytest.mark.regression
    def test_a_package_with_no_tests_directory_is_judged_against_its_base(
        self, judged_report: Report
    ) -> None:
        owners = {
            (finding.kind, finding.enclosure.function): finding.owner
            for finding in judged_report.findings
        }
        assert owners['flow-failure-as-none', 'pkg.totals:read_price'] == 'yours'


class TestExportAttributes:
    @pytest.fixture
    def changed_repository(self, scratch_repository: ScratchRepository) -> ScratchRepository:
        scratch_repository.create({**BASE_FILES, '.gitattributes': 'totals.py export-ignore\n'})
        scratch_repository.write_files(NONE_ON_FAILURE)
        return scratch_repository

    @pytest.mark.regression
    def test_a_base_file_that_archives_leave_out_is_measured(self, judged_report: Report) -> None:
        assert judged_report.readings['before'].code_lines == 2


class TestAbsoluteSymlink:
    @pytest.fixture
    def changed_repository(self, scratch_repository: ScratchRepository) -> ScratchRepository:
        scratch_repository.create(BASE_FILES)
        scratch_repository.root.joinpath('pkg', 'prices.csv').symlink_to('/srv/prices.csv')
        scratch_repository.commit_all()
        scratch_repository.write_files(NONE_ON_FAILURE)
        return scratch_repository

    @pytest.mark.regression
    def test_a_package_holding_an_absolute_symlink_is_judged(self, judged_report: Report) -> None:
        assert 'pkg/totals.py' in judged_report.files


class TestRefusals:
    @pytest.mark.regression
    def test_a_folder_outside_git_is_refused_in_one_line(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main((
            'report',
            'open',
            str(tmp_path),
            '--package',
            str(tmp_path),
            '--tests',
            str(tmp_path),
        ))
        printed = capsys.readouterr()
        [line] = printed.err.splitlines()
        assert code == ExitCode.FAILED
        assert 'cannot read a git repository' in line

    def test_an_unknown_base_is_refused_in_one_line(
        self, changed_repository: ScratchRepository, capsys: pytest.CaptureFixture[str]
    ) -> None:
        root = str(changed_repository.root)
        folders = ('--package', f'{root}/pkg', '--tests', f'{root}/tests')
        code = main(('report', 'open', root, *folders, '--base', 'nosuch'))
        printed = capsys.readouterr()
        [line] = printed.err.splitlines()
        assert code == ExitCode.FAILED
        assert 'nosuch names no commit' in line

    def test_a_measured_report_without_its_folders_is_a_usage_error(
        self, changed_repository: ScratchRepository, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(('report', 'open', str(changed_repository.root), '--kind', 'survey'))
        assert code == ExitCode.USAGE
        assert 'a survey report needs --package and --tests' in capsys.readouterr().err
