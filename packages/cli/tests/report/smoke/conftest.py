"""A package with a new smell, judged by the report command, for the tests of what comes after."""

from pathlib import Path
from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_cli import main
from radaway_core.report.schemas import ReportState
from radaway_core.report.store import load_report
from radaway_testkit.scratch import BASE_FILES, NONE_ON_FAILURE

if TYPE_CHECKING:
    from radaway_core.report.domain import Report
    from radaway_testkit.repositories import ScratchRepository


@pytest.fixture
def changed_repository(scratch_repository: ScratchRepository) -> ScratchRepository:
    scratch_repository.create(BASE_FILES)
    scratch_repository.write_files(NONE_ON_FAILURE)
    return scratch_repository


@pytest.fixture
def judged_state(
    changed_repository: ScratchRepository, capsys: pytest.CaptureFixture[str]
) -> ReportState:
    root = str(changed_repository.root)
    main(('report', 'open', root, '--package', f'{root}/pkg', '--tests', f'{root}/tests'))
    printed = capsys.readouterr()
    return msgspec.json.decode(printed.out, type=ReportState)


@pytest.fixture
def judged_folder(judged_state: ReportState) -> str:
    return str(Path(judged_state.report).parent)


@pytest.fixture
def judged_report(judged_state: ReportState) -> Report:
    record = Path(judged_state.report).with_suffix('.json')
    return load_report(record)
