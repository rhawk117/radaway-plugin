"""The thirteen packages of the test burden study: seven that decide the verdict, six beside."""

from radaway_study import pinned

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
