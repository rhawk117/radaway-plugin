"""The project's own read hook reports what ruff and ty find in the file that was read."""

import os
import sys
from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_testkit.children import ChildRunner

if TYPE_CHECKING:
    from pathlib import Path

UNUSED_IMPORT = 'unused-import'


class ReadContext(msgspec.Struct, frozen=True, kw_only=True, rename='camel'):
    additional_context: str


class ReadAnswer(msgspec.Struct, frozen=True, kw_only=True, rename='camel'):
    hook_specific_output: ReadContext


class TestDiagnoseHook:
    @pytest.fixture
    def coloured_runner(self, repository_root: Path) -> ChildRunner:
        project = {'CLAUDE_PROJECT_DIR': str(repository_root), 'UV_NO_SYNC': '1'}
        return ChildRunner(
            cwd=repository_root,
            env={**os.environ, **project, 'FORCE_COLOR': '1', 'CLICOLOR_FORCE': '1'},
        )

    @pytest.fixture
    def flawed_module(self, tmp_path: Path) -> Path:
        module = tmp_path.joinpath('flawed.py')
        module.write_text('import os\n', encoding='utf-8')
        return module

    @pytest.mark.regression
    def test_findings_are_reported_where_colour_is_forced(
        self, repository_root: Path, coloured_runner: ChildRunner, flawed_module: Path
    ) -> None:
        script = repository_root.joinpath('.claude', 'hooks', 'pyhooks.py')
        read = {'tool_name': 'Read', 'tool_input': {'file_path': str(flawed_module)}}
        payload = msgspec.json.encode(read).decode()
        finished = coloured_runner.run(sys.executable, str(script), 'diagnose', stdin=payload)
        answer = msgspec.json.decode(finished.out, type=ReadAnswer)
        assert UNUSED_IMPORT in answer.hook_specific_output.additional_context
