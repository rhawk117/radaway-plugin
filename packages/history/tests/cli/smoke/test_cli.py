"""The hotspots command line over a real repository, and its refusal outside one."""

import json
from typing import TYPE_CHECKING

import pytest
from radaway_core.cli import EXIT_FAILED, EXIT_OK
from radaway_history import main
from radaway_testkit.repositories import ScratchRepository

if TYPE_CHECKING:
    from pathlib import Path


class TestHotspotsCommand:
    @pytest.fixture
    def repository(self, tmp_path: Path) -> Path:
        repository = ScratchRepository(root=tmp_path).create({'a.py': 'one\n', 'b.md': 'hi\n'})
        repository.commit_files({'a.py': 'one\ntwo\n'})
        return tmp_path

    def test_hotspots_print_as_json(
        self, repository: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main([str(repository), '--suffix', '.py', '--top', '1'])
        report = json.loads(capsys.readouterr().out)
        [hotspot] = report['hotspots']
        assert code == EXIT_OK
        assert report['commits_read'] == 2
        assert hotspot['file'] == 'a.py'

    def test_outside_git_the_command_exits_one(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        plain = tmp_path.joinpath('plain')
        plain.mkdir()
        code = main([str(plain)])
        assert code == EXIT_FAILED
        assert 'git log failed' in capsys.readouterr().err
