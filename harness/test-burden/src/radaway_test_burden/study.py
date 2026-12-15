"""The thirteen packages of the test burden study: seven that decide the verdict, six beside."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_study import pinned

if TYPE_CHECKING:
    from collections.abc import Sequence

DECIDING = (
    pinned.CELERY,
    pinned.PYLINT,
    pinned.SCRAPY,
    pinned.SPHINX,
    pinned.MITMPROXY,
    pinned.MATPLOTLIB,
    pinned.SQLALCHEMY,
)

BESIDE = (
    pinned.SUPERAGI,
    pinned.DAGSTER,
    pinned.PREFECT,
    pinned.CONDA,
    pinned.DJANGO,
    pinned.TWISTED,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class BurdenStudy:
    deciding: Sequence[pinned.StudyPackage] = ()
    beside: Sequence[pinned.StudyPackage] = ()


BURDEN_STUDY = BurdenStudy(deciding=DECIDING, beside=BESIDE)
