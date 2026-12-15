"""A constant is shared only when one definition is imported by many modules."""

import contextlib
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from radaway_radengine.detectors.domain import Limits
from radaway_radengine.detectors.envy import ConstantDependencies
from radaway_testkit.sources import SourceTree

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping

    from radaway_radengine.detectors.domain import Detector

LIMIT = Limits().constant_importers
SHARED_MARK = 'is imported by'
DEFINITION = 'STUDY = 1\n'
ABSOLUTE_IMPORT = 'from pkg.home import STUDY\n'
RELATIVE_IMPORT = 'from .home import STUDY\n'
RELATIVE_USERS = 2


@pytest.fixture(scope='module')
def constant_detector() -> Detector:
    return ConstantDependencies(limits=Limits())


@contextlib.contextmanager
def open_tree() -> Generator[SourceTree]:
    with tempfile.TemporaryDirectory() as folder:
        yield SourceTree(root=Path(folder))


def find_shared(detector: Detector, files: Mapping[str, str]) -> set[str]:
    with open_tree() as tree:
        corpus = tree.load(files)
        found = detector.find_problems(corpus)
        return {finding.summary for finding in found if SHARED_MARK in finding.summary}


def define_homes(count: int) -> dict[str, str]:
    return {f'pkg/home{index}.py': DEFINITION for index in range(count)}


def import_each(count: int) -> dict[str, str]:
    return {f'pkg/user{index}.py': f'from pkg.home{index} import STUDY\n' for index in range(count)}


def import_home(prefix: str, statement: str, count: int) -> dict[str, str]:
    return {f'pkg/{prefix}{index}.py': statement for index in range(count)}


class TestSharedConstants:
    @pytest.mark.regression
    def test_same_named_constants_of_different_modules_are_not_counted_together(
        self, constant_detector: Detector
    ) -> None:
        files = {**define_homes(LIMIT), **import_each(LIMIT)}
        assert not find_shared(constant_detector, files)

    def test_one_constant_imported_by_enough_modules_is_shared(
        self, constant_detector: Detector
    ) -> None:
        users = import_home('user', ABSOLUTE_IMPORT, LIMIT)
        found = find_shared(constant_detector, {'pkg/home.py': DEFINITION, **users})
        assert f'STUDY is imported by {LIMIT} modules' in found

    def test_a_constant_imported_both_ways_is_counted_once_per_definition(
        self, constant_detector: Detector
    ) -> None:
        relative = import_home('near', RELATIVE_IMPORT, RELATIVE_USERS)
        absolute = import_home('far', ABSOLUTE_IMPORT, LIMIT)
        files = {'pkg/home.py': DEFINITION, **relative, **absolute}
        found = find_shared(constant_detector, files)
        assert f'STUDY is imported by {LIMIT + RELATIVE_USERS} modules' in found
