"""An option nobody sets is reported; a call through another imported module is not a caller."""

from typing import TYPE_CHECKING

import pytest
from radaway_radengine.detectors.domain import Limits
from radaway_radengine.detectors.flexibility import DeadFlexibility
from radaway_testkit.sources import SourceTree

if TYPE_CHECKING:
    from pathlib import Path

COMMAND = """
import subprocess


class Command:
    def run(self, target, verbose=False):
        return subprocess.run([target], check=False)
"""
CALLED_WITHOUT_THE_OPTION = """
from pkg.command import Command


def start():
    return Command().run('true')
"""


class TestDeadFlexibility:
    @pytest.fixture
    def tree(self, tmp_path: Path) -> SourceTree:
        return SourceTree(root=tmp_path)

    def find_unset(self, tree: SourceTree, files: dict[str, str]) -> list[str]:
        found = DeadFlexibility(limits=Limits()).find_problems(tree.load(files))
        return [finding.summary for finding in found]

    def test_a_stdlib_call_of_the_same_name_is_not_a_caller(self, tree: SourceTree) -> None:
        assert not self.find_unset(tree, {'pkg/command.py': COMMAND})

    def test_an_option_no_real_caller_sets_is_reported(self, tree: SourceTree) -> None:
        files = {'pkg/command.py': COMMAND, 'pkg/start.py': CALLED_WITHOUT_THE_OPTION}
        [summary] = self.find_unset(tree, files)
        assert summary == (
            "pkg.command:Command.run: options ['verbose'] are never set by any of 1 callers"
        )
