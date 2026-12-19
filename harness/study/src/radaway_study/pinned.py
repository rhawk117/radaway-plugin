"""The thirteen study packages every experiment that measures them pins to the same commits."""

from pathlib import PurePosixPath

from radaway_study.packages import StudyPackage

SUPERAGI = StudyPackage(
    name='SuperAGI',
    folder=PurePosixPath('superagi'),
    measured='0ceb9eb68be57ce227ba594f6a2190594b407f97',
    counted_until='c3c1982e7bd6a11cfed53c5a193ea502f924b1b6',
    subjects_read=47,
    not_a_fix=1,
    too_vague=9,
)

DAGSTER = StudyPackage(
    name='dagster',
    folder=PurePosixPath('python_modules/dagster/dagster'),
    measured='2650a72f196b0b501e302f8a9cf54d661a9e3b1f',
    counted_until='afa38da5e107662d3b620bbb01cd3f53ba105c7e',
    subjects_read=50,
    not_a_fix=4,
)

PREFECT = StudyPackage(
    name='prefect',
    folder=PurePosixPath('src/prefect'),
    measured='1aa0186ddab86038d35cfcf9f0d2cc3d32471b03',
    counted_until='8efb12f69b0cd25cb5e06d150daf435e9861d7c1',
    subjects_read=50,
)

CONDA = StudyPackage(
    name='conda',
    folder=PurePosixPath('conda'),
    measured='cc21508563912268649f207723fd5114fa21b906',
    counted_until='ed3bde8515aee49ebfd28ef09d41c2bbcd9769f6',
    subjects_read=30,
    not_a_fix=3,
)

CELERY = StudyPackage(
    name='celery',
    folder=PurePosixPath('celery'),
    measured='3f2aed4b565d0d9dc4c8dc7fec6e8516a29017ba',
    counted_until='5c67264064e141411af2ed10ae7aa63d967a8d05',
    subjects_read=50,
    not_a_fix=3,
    too_vague=2,
)

PYLINT = StudyPackage(
    name='pylint',
    folder=PurePosixPath('pylint'),
    measured='3e9e613bf5e84c9078466c8650209079a4e8ce4b',
    counted_until='0cf049ca0afe03826f9124643bf9cb9cbdb2b341',
    subjects_read=50,
)

SCRAPY = StudyPackage(
    name='scrapy',
    folder=PurePosixPath('scrapy'),
    measured='37be9da4e4d65c90b26197b7efafde0f213e56b0',
    counted_until='d2052b866c35f036d00307b80208b47ba1f9aa6f',
    subjects_read=50,
    not_a_fix=2,
    too_vague=3,
)

SPHINX = StudyPackage(
    name='sphinx',
    folder=PurePosixPath('sphinx'),
    measured='19dfc3f5afa31407df2c009540237bd09731a51b',
    counted_until='793bb7e01c2196250d2ac644d6cc85af3efb53b9',
    subjects_read=38,
    not_a_fix=4,
    too_vague=2,
)

MITMPROXY = StudyPackage(
    name='mitmproxy',
    folder=PurePosixPath('mitmproxy'),
    measured='18eb29c7364bb5dafab1af3e4259e70b9a5fbfc3',
    counted_until='046618526875cad96d23043bef78b3ffd422b033',
    subjects_read=36,
    not_a_fix=5,
    too_vague=1,
)

MATPLOTLIB = StudyPackage(
    name='matplotlib',
    folder=PurePosixPath('lib/matplotlib'),
    measured='7025fb9b5d35de66a3abcd51f0e15b87950f34f2',
    counted_until='f8c028304a90dea3d20aa3dbae189cf698ae8f6b',
    subjects_read=50,
    not_a_fix=5,
)

SQLALCHEMY = StudyPackage(
    name='sqlalchemy',
    folder=PurePosixPath('lib/sqlalchemy'),
    measured='0683eb9b9b54f6a6f62a56a08868232328796c90',
    counted_until='a754bdfeb83e5eff76a496a9368e37bb0b749850',
    subjects_read=50,
    not_a_fix=6,
    too_vague=2,
)

DJANGO = StudyPackage(
    name='django',
    folder=PurePosixPath('django'),
    measured='3d819e23240ab6f903eb60d76237628981fd52b5',
    counted_until='fe7b7dc8b47937e6e4e7979a8b2ec1ba0fa122b2',
    subjects_read=50,
    not_a_fix=11,
    too_vague=10,
)

TWISTED = StudyPackage(
    name='twisted',
    folder=PurePosixPath('src/twisted'),
    measured='0e4ee19218e2bf02de8324e909626afb99e8829e',
    counted_until='8ea2370e8d34e71ff6765ab4739419e309230486',
    subjects_read=50,
    not_a_fix=30,
    too_vague=3,
)
