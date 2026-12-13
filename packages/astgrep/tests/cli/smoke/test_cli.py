"""The astgrep command line: the rule pack applied to paths, and read-only queries."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_astgrep import main
from radaway_astgrep.scan import HIT_DECODER
from radaway_core.cli import EXIT_FAILED, EXIT_OK

if TYPE_CHECKING:
    from pathlib import Path


class FoundCall(msgspec.Struct, frozen=True, kw_only=True):
    text: str


class TestScanCommand:
    @pytest.fixture
    def pack_fixtures(self, repository_root: Path) -> Path:
        return repository_root.joinpath('harness', 'testkit', 'fixtures', 'pack')

    def read_rule_ids(self, capsys: pytest.CaptureFixture[str]) -> set[str]:
        lines = capsys.readouterr().out.splitlines()
        return {hit.rule_id for hit in map(HIT_DECODER.decode, lines)}

    def test_clean_code_prints_nothing(
        self, pack_fixtures: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        clean = str(pack_fixtures.joinpath('clean'))
        code = main(('scan', clean))
        assert code == EXIT_OK
        assert not self.read_rule_ids(capsys)

    def test_the_filter_keeps_only_the_named_rule(
        self, pack_fixtures: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        smells = str(pack_fixtures.joinpath('smells'))
        main(('scan', smells, '--rule-filter', '^type-tuple-return$'))
        assert self.read_rule_ids(capsys) == {'type-tuple-return'}


class TestQueryCommand:
    def test_a_pattern_query_finds_the_call(
        self, isolated_workdir: Path, capfd: pytest.CaptureFixture[str]
    ) -> None:
        isolated_workdir.joinpath('calls.py').write_text('total = add(1, 2)\n', encoding='utf-8')
        code = main(('query', 'run', '-l', 'python', '-p', 'add($$$)', '--json=stream', '.'))
        [line] = capfd.readouterr().out.splitlines()
        found = msgspec.json.decode(line, type=FoundCall)
        assert code == EXIT_OK
        assert found.text == 'add(1, 2)'

    @pytest.mark.usefixtures('isolated_workdir')
    def test_a_refused_query_says_why(self, capsys: pytest.CaptureFixture[str]) -> None:
        code = main(('query', 'run', '-p', 'add($A)', '--rewrite=sub($A)'))
        assert code == EXIT_FAILED
        assert 'refused the ast-grep query' in capsys.readouterr().err
