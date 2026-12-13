"""Asks the repository's own ruff and eslint what rules and settings they have."""

import shutil
import subprocess
from dataclasses import dataclass
from typing import TYPE_CHECKING

import msgspec
from radaway_core.util import check_exit_succeeded

from radaway_instructions.catalog.domain import EslintRule, RuffRule
from radaway_instructions.errors import (
    EslintMissingError,
    LinterFailedError,
    LinterMissingError,
)

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

ESLINT_SCRIPT = (
    "const {builtinRules} = require('eslint/use-at-your-own-risk');"
    'const rows = [...builtinRules].map(([name, rule]) => ({name, '
    "description: (rule.meta && rule.meta.docs && rule.meta.docs.description) || ''}));"
    'console.log(JSON.stringify(rows));'
)
RUFF_RULES_DECODER = msgspec.json.Decoder(list[RuffRule])
ESLINT_RULES_DECODER = msgspec.json.Decoder(list[EslintRule])


DETAIL_LIMIT = 400
MODULE_MISSING = 'MODULE_NOT_FOUND'


def run_tool(command: Sequence[str], root: Path) -> str:
    program, *arguments = command
    executable = shutil.which(program)
    if executable is None:
        raise LinterMissingError(tool=program)

    resolved = (executable, *arguments)
    finished = subprocess.run(resolved, cwd=root, capture_output=True, text=True, check=False)  # noqa: S603  the repository's own ruff or node, resolved on PATH, with fixed arguments
    if check_exit_succeeded(finished.returncode):
        return finished.stdout

    detail = finished.stderr.strip()
    raise LinterFailedError(
        arguments=command, code=finished.returncode, detail=detail[-DETAIL_LIMIT:]
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class LintRepository:
    root: Path

    def find_ruff(self) -> list[str]:
        locked = self.root.joinpath('uv.lock').exists()
        pinned = locked and shutil.which('uv') is not None
        return ['uv', 'run', '--frozen', 'ruff'] if pinned else ['ruff']

    def describe_ruff(self) -> str:
        return run_tool((*self.find_ruff(), '--version'), self.root).strip()

    def load_ruff_rules(self) -> list[RuffRule]:
        command = (*self.find_ruff(), 'rule', '--all', '--output-format', 'json')
        return RUFF_RULES_DECODER.decode(run_tool(command, self.root))

    def read_ruff_settings(self) -> list[str]:
        probe = next(self.root.rglob('*.py'), self.root.joinpath('probe.py'))
        command = (*self.find_ruff(), 'check', '--show-settings', str(probe))
        return run_tool(command, self.root).splitlines()

    def load_eslint_rules(self) -> list[EslintRule]:
        try:
            listed = run_tool(('node', '-e', ESLINT_SCRIPT), self.root)
        except LinterFailedError as error:
            if MODULE_MISSING in error.detail:
                raise EslintMissingError from error

            raise

        return ESLINT_RULES_DECODER.decode(listed)
