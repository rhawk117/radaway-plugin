"""An option nobody sets is reported; a call through another imported module is not a caller."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.detectors.domain import Limits
from radaway_core.checks.detectors.flexibility import DeadFlexibility

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from radaway_core.checks.detectors.domain import Detector
    from radaway_testkit.sources import SourceTree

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
    def detector(self) -> Detector:
        return DeadFlexibility(limits=Limits())

    def find_unset(
        self, source_tree: SourceTree, detector: Detector, files: Mapping[str, str]
    ) -> Sequence[str]:
        found = detector.find_problems(source_tree.load(files))
        return tuple(finding.summary for finding in found)

    def test_a_stdlib_call_of_the_same_name_is_not_a_caller(
        self, source_tree: SourceTree, detector: Detector
    ) -> None:
        assert not self.find_unset(source_tree, detector, {'pkg/command.py': COMMAND})

    def test_an_option_no_real_caller_sets_is_reported(
        self, source_tree: SourceTree, detector: Detector
    ) -> None:
        files = {'pkg/command.py': COMMAND, 'pkg/start.py': CALLED_WITHOUT_THE_OPTION}
        [summary] = self.find_unset(source_tree, detector, files)
        assert summary == (
            "pkg.command:Command.run: options ['verbose'] are never set by any of 1 callers"
        )
