"""The check command: the gauge, what it is narrowed to, and comparing with an earlier run."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_cli import main
from radaway_cli.app import ExitCode
from radaway_cli.commands.check import CheckReport

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


def read_report(capsys: pytest.CaptureFixture[str]) -> CheckReport:
    printed = capsys.readouterr()
    return msgspec.json.decode(printed.out, type=CheckReport)


class TestReading:
    @pytest.fixture
    def shop_arguments(self, shop_package: Path, shop_tests: Path) -> Sequence[str]:
        return ('check', str(shop_package), str(shop_tests))

    @pytest.fixture
    def saved(self, shop_arguments: Sequence[str], tmp_path: Path) -> Path:
        target = tmp_path.joinpath('before.json')
        main((*shop_arguments, '--top', '1', '--save', str(target)))
        return target

    def test_the_gauge_comes_first(
        self, shop_arguments: Sequence[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(shop_arguments)
        assert code == ExitCode.PASSED
        assert capsys.readouterr().out.startswith('Dosimeter: ')

    def test_comparing_the_same_code_reports_no_change(
        self, shop_arguments: Sequence[str], saved: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        capsys.readouterr()
        main((*shop_arguments, '--compare', str(saved), '--json'))
        assert read_report(capsys).change.endswith('same grade, weight +0')

    def test_only_narrows_the_run_to_the_named_checks(
        self, shop_arguments: Sequence[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        main((*shop_arguments, '--only', 'data-clumps', 'type-tuple-return', '--json'))
        report = read_report(capsys)
        assert report.counts == {'data-clumps': 1, 'type-tuple-return': 0}
        assert report.notes.keys() == {'data-clumps'}

    def test_a_detector_finding_names_every_place(
        self, shop_arguments: Sequence[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        main((*shop_arguments, '--only', 'data-clumps', '--json'))
        [clump] = read_report(capsys).reading.items
        assert len(clump.sites) == 3

    def test_top_leaves_the_count_whole(
        self, shop_arguments: Sequence[str], capsys: pytest.CaptureFixture[str]
    ) -> None:
        main((*shop_arguments, '--top', '1', '--json'))
        reading = read_report(capsys).reading
        assert len(reading.items) == 1
        assert reading.findings > 1

    def test_a_single_file_is_judged(
        self, shop_package: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        file = str(shop_package.joinpath('billing.py'))
        main(('check', file, '--json', '--top', '0'))
        assert {item.file for item in read_report(capsys).reading.items} == {file}

    def test_a_file_that_does_not_parse_is_named(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        tmp_path.joinpath('broken.py').write_text('def (:\n', encoding='utf-8')
        main(('check', str(tmp_path)))
        assert 'broken.py: it does not parse' in capsys.readouterr().out


class TestSections:
    def test_fallout_ranks_the_heaviest_function_first(
        self, pack_fixtures: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        ledger = str(pack_fixtures.joinpath('fallout', 'ledger'))
        tests = str(pack_fixtures.joinpath('fallout', 'tests'))
        main(('check', ledger, tests, '--fallout', '--top', '1'))
        assert 'fallout 27 ledger.books:Book.__init__ ' in capsys.readouterr().out

    def test_fallout_keeps_to_the_files_counted(
        self, shop_package: Path, shop_tests: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        roots = (str(shop_package), str(shop_tests))
        billing = str(shop_package.joinpath('billing.py'))
        main(('check', *roots, '--files', billing, '--fallout', '--json'))
        fallout = read_report(capsys).fallout
        assert fallout
        assert {weight.file for weight in fallout.weights} == {'shop/billing.py'}

    def test_noise_under_the_limit_passes(
        self, shop_package: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(('check', str(shop_package), '--noise', '100000'))
        printed = capsys.readouterr().out
        assert code == ExitCode.PASSED
        assert 'PASS noise ' in printed
        assert 'FAIL noise ' not in printed

    def test_noise_over_the_limit_fails(
        self, pack_fixtures: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        smells = str(pack_fixtures.joinpath('smells'))
        code = main(('check', smells, '--only', 'flow-failure-as-none', '--noise', '0'))
        assert code == ExitCode.FAILED
        assert 'FAIL noise flow-failure-as-none: ' in capsys.readouterr().out


class TestListing:
    def test_every_check_is_named_without_a_path(self, capsys: pytest.CaptureFixture[str]) -> None:
        code = main(('check', '--list'))
        listed = set(capsys.readouterr().out.split())
        assert code == ExitCode.PASSED
        assert listed.issuperset(('type-tuple-return', 'data-clumps'))


class TestUsage:
    def test_a_run_without_a_path_is_a_usage_error(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert main(('check',)) == ExitCode.USAGE
        assert 'check needs a path' in capsys.readouterr().err

    def test_a_path_that_does_not_exist_is_a_usage_error(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        gone = tmp_path.joinpath('gone')
        assert main(('check', str(gone))) == ExitCode.USAGE
        assert 'does not exist' in capsys.readouterr().err

    def test_an_unknown_option_is_a_usage_error(self, shop_package: Path) -> None:
        assert main(('check', str(shop_package), '--nonsense')) == ExitCode.USAGE

    def test_an_unknown_check_is_named(
        self, shop_package: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(('check', str(shop_package), '--only', 'nonsense'))
        assert code == ExitCode.FAILED
        assert 'no rule or detector is called nonsense' in capsys.readouterr().err
