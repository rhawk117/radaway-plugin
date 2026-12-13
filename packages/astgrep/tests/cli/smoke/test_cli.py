"""The astgrep command line: the rule pack applied to paths, and read-only queries."""

import contextlib
import io
from typing import TYPE_CHECKING

import msgspec
import pytest
from hypothesis import given
from hypothesis import strategies as st
from radaway_astgrep import main
from radaway_astgrep.query import REWRITING_FLAGS
from radaway_astgrep.scan import HIT_DECODER
from radaway_core.cli import EXIT_FAILED, EXIT_OK

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

QUERY_SUBCOMMANDS = ('run', 'scan')
REFUSAL = 'refused the ast-grep query'
WORDS = st.lists(st.from_regex(r'[a-z$()]{1,6}', fullmatch=True), max_size=4)
SUBCOMMANDS = st.from_regex(r'[a-z]{2,8}', fullmatch=True)


class FoundCall(msgspec.Struct, frozen=True, kw_only=True):
    text: str


def check_other_subcommand(word: str) -> bool:
    return word not in QUERY_SUBCOMMANDS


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

    def check_refused(self, arguments: Sequence[str]) -> bool:
        with contextlib.redirect_stderr(io.StringIO()) as err:
            code = main(('query', *arguments))
        return code == EXIT_FAILED and REFUSAL in err.getvalue()

    @given(
        subcommand=st.sampled_from(QUERY_SUBCOMMANDS),
        flag=st.sampled_from(sorted(REWRITING_FLAGS)),
        before=WORDS,
        after=WORDS,
    )
    def test_a_rewriting_flag_anywhere_is_refused(
        self, *, subcommand: str, flag: str, before: list[str], after: list[str]
    ) -> None:
        assert self.check_refused((subcommand, *before, flag, *after))

    @given(subcommand=SUBCOMMANDS.filter(check_other_subcommand), words=WORDS)
    def test_any_other_subcommand_is_refused(self, subcommand: str, words: list[str]) -> None:
        assert self.check_refused((subcommand, *words))

    @given(words=WORDS)
    def test_a_scan_without_inline_rules_is_refused(self, words: list[str]) -> None:
        assert self.check_refused(('scan', *words))
