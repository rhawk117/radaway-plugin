"""Distance between folders in the package tree and the deepest folder holding several."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import PurePosixPath


def check_holds_every_folder(holder: PurePosixPath, folders: Iterable[PurePosixPath]) -> bool:
    outside = {folder for folder in folders if not folder.is_relative_to(holder)}
    return not outside


def find_deepest_common_folder(first: PurePosixPath, *others: PurePosixPath) -> PurePosixPath:
    """Return the deepest folder that contains every given folder."""
    ancestors = (first, *first.parents)
    return next(holder for holder in ancestors if check_holds_every_folder(holder, others))


def measure_folder_distance(first: PurePosixPath, second: PurePosixPath) -> int:
    """Return depth(a) + depth(b) - 2 * depth(deepest common folder)."""
    shared = find_deepest_common_folder(first, second)
    total_depth = len(first.parts) + len(second.parts)
    return total_depth - 2 * len(shared.parts)
