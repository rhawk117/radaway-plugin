"""Folder distance is a metric on the tree, and the common folder is the deepest holder."""

from pathlib import PurePosixPath

from hypothesis import assume, example, given
from hypothesis import strategies as st
from radaway_study.placement.folders import find_deepest_common_folder, measure_folder_distance

NAMES = st.sampled_from(('a', 'b', 'c'))


def make_folder(names: list[str]) -> PurePosixPath:
    return PurePosixPath(*names)


FOLDERS = st.lists(NAMES, max_size=4).map(make_folder)
FOLDER_SETS = st.lists(FOLDERS, min_size=1, max_size=5)


class TestFolderDistance:
    @given(first=FOLDERS, second=FOLDERS)
    def test_distance_is_the_same_in_both_directions(
        self, first: PurePosixPath, second: PurePosixPath
    ) -> None:
        assert measure_folder_distance(first, second) == measure_folder_distance(second, first)

    @given(first=FOLDERS, second=FOLDERS)
    def test_distance_is_zero_only_for_the_same_folder(
        self, first: PurePosixPath, second: PurePosixPath
    ) -> None:
        assert (measure_folder_distance(first, second) == 0) == (first == second)

    @given(parent=FOLDERS, first=NAMES, second=NAMES)
    @example(
        parent=PurePosixPath('superagi'),
        first='tools',
        second='agent',
    )
    def test_sibling_folders_are_two_apart(
        self, parent: PurePosixPath, first: str, second: str
    ) -> None:
        assume(first != second)
        assert measure_folder_distance(parent.joinpath(first), parent.joinpath(second)) == 2

    def test_a_folder_is_two_from_its_grandchild(self) -> None:
        grandchild = PurePosixPath('superagi/tools/email')
        assert measure_folder_distance(PurePosixPath('superagi'), grandchild) == 2


class TestDeepestCommonFolder:
    @given(folders=FOLDER_SETS)
    def test_the_common_folder_contains_every_folder(self, folders: list[PurePosixPath]) -> None:
        common = find_deepest_common_folder(*folders)
        outside = {folder for folder in folders if not folder.is_relative_to(common)}
        assert not outside

    @given(folders=FOLDER_SETS, candidate=FOLDERS)
    def test_no_deeper_folder_contains_every_folder(
        self, folders: list[PurePosixPath], candidate: PurePosixPath
    ) -> None:
        common = find_deepest_common_folder(*folders)
        outside = {folder for folder in folders if not folder.is_relative_to(candidate)}
        assume(not outside)
        assert common.is_relative_to(candidate)

    def test_tools_below_one_package_share_that_package(self) -> None:
        folders = (PurePosixPath('superagi/tools/email'), PurePosixPath('superagi/tools/jira'))
        assert find_deepest_common_folder(*folders) == PurePosixPath('superagi/tools')
