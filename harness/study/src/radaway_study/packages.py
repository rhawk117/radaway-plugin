"""One package of a clone, with its measured commit and the commit it is counted until."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import PurePosixPath


@dataclass(frozen=True, slots=True, kw_only=True)
class StudyPackage:
    name: str
    folder: PurePosixPath
    measured: str
    counted_until: str
    subjects_read: int = 0
    not_a_fix: int = 0
    too_vague: int = 0
