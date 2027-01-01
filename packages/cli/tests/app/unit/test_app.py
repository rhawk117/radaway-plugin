"""The shared command line: the menu, exit codes, and how failures reach standard error."""

from typing import TYPE_CHECKING

import pytest
from hypothesis import given
from hypothesis import strategies as st
from radaway_cli.app import ExitCode, Program, create_app, run_app
from radaway_cli.errors import join_choices
from radaway_testkit.fakes import BrokenCommand, FixedCommand

if TYPE_CHECKING:
    from cyclopts import App

PROGRAM = Program(name='radaway-test', help='a test program')


class TestJoinChoices:
    names = st.lists(st.from_regex(r'[a-z]{3,8}', fullmatch=True), min_size=1, unique=True)

    @given(names=names)
    def test_every_name_is_offered(self, names: list[str]) -> None:
        joined = join_choices(names)
        missing = {name for name in names if name not in joined}
        assert not missing

    @given(names=names)
    def test_the_last_name_follows_or(self, names: list[str]) -> None:
        expected_tail = f' or {names[-1]}' if len(names) > 1 else names[-1]
        assert join_choices(names).endswith(expected_tail)


class TestRunApp:
    @pytest.fixture
    def app(self) -> App:
        commands = (
            FixedCommand(name='pass'),
            FixedCommand(name='fail', outcome=ExitCode.FAILED),
            BrokenCommand(),
        )
        return create_app(PROGRAM, commands)

    def run_quietly(self, app: App, argv: list[str]) -> int:
        return run_app(PROGRAM.name, app, argv)

    def test_a_command_returns_its_exit_code(self, app: App) -> None:
        assert self.run_quietly(app, ['pass']) == ExitCode.PASSED
        assert self.run_quietly(app, ['fail']) == ExitCode.FAILED

    @pytest.mark.regression
    def test_the_version_flag_is_answered(
        self, app: App, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert self.run_quietly(app, ['--version']) == ExitCode.PASSED
        assert capsys.readouterr().out.strip()

    def test_a_missing_command_is_a_usage_error(
        self, app: App, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = self.run_quietly(app, [])
        assert code == ExitCode.USAGE
        assert 'a command is required' in capsys.readouterr().err

    def test_an_unknown_command_lists_the_choices(
        self, app: App, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = self.run_quietly(app, ['nope'])
        assert code == ExitCode.USAGE
        assert 'choose from pass, fail or broken' in capsys.readouterr().err

    def test_a_radaway_failure_exits_one_with_its_message(
        self, app: App, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = self.run_quietly(app, ['broken'])
        assert code == ExitCode.FAILED
        assert capsys.readouterr().err.strip() == 'radaway-test: the instrument broke'
