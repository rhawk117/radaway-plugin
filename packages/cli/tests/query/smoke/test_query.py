"""The query command: a read-only ast-grep search, and the refusal of one that rewrites."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_cli import main
from radaway_cli.app import ExitCode

if TYPE_CHECKING:
    from pathlib import Path


class FoundCall(msgspec.Struct, frozen=True, kw_only=True):
    text: str


class TestQueryCommand:
    def test_a_pattern_query_finds_the_call(
        self, isolated_workdir: Path, capfd: pytest.CaptureFixture[str]
    ) -> None:
        isolated_workdir.joinpath('calls.py').write_text('total = add(1, 2)\n', encoding='utf-8')
        code = main(('query', 'run', '-l', 'python', '-p', 'add($$$)', '--json=stream', '.'))
        [line] = capfd.readouterr().out.splitlines()
        found = msgspec.json.decode(line, type=FoundCall)
        assert code == ExitCode.PASSED
        assert found.text == 'add(1, 2)'

    @pytest.mark.usefixtures('isolated_workdir')
    def test_a_refused_query_says_why(self, capsys: pytest.CaptureFixture[str]) -> None:
        code = main(('query', 'run', '-p', 'add($A)', '--rewrite=sub($A)'))
        assert code == ExitCode.FAILED
        assert 'refused the ast-grep query' in capsys.readouterr().err
