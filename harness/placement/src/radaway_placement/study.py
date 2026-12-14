"""The four study packages, each with its measured commit and the commit it is counted until."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_study import pinned

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.packages import StudyPackage


@dataclass(frozen=True, slots=True, kw_only=True)
class Study:
    listed: StudyPackage
    others: Sequence[StudyPackage] = ()

    @property
    def packages(self) -> Sequence[StudyPackage]:
        return (self.listed, *self.others)


STUDY = Study(listed=pinned.SUPERAGI, others=(pinned.DAGSTER, pinned.PREFECT, pinned.CONDA))
