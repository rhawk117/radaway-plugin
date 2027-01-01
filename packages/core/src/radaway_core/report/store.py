"""Where reports live on disk, and reading and writing one as JSON beside its Markdown."""

from typing import TYPE_CHECKING

import msgspec

from radaway_core.report.domain import Report
from radaway_core.report.errors import ReportMissingError
from radaway_core.report.writers import render_report

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_core.report.repository import Repository

REPORTS_DIRECTORY = '.radaway'
REPORT_FILE = 'report.json'
REPORT_DECODER = msgspec.json.Decoder(Report)


def locate_report(path: Path) -> Path:
    return path.joinpath(REPORT_FILE) if path.is_dir() else path


def load_report(path: Path) -> Report:
    try:
        encoded = path.read_bytes()
    except FileNotFoundError as error:
        raise ReportMissingError(path=path) from error

    return REPORT_DECODER.decode(encoded)


def save_report(report: Report, target: Path) -> None:
    encoded = msgspec.json.format(msgspec.json.encode(report), indent=1)
    target.write_bytes(encoded + b'\n')
    target.with_suffix('.md').write_text(render_report(report), encoding='utf-8')


def create_report_folder(repository: Repository, report: Report, label: str) -> Path:
    stamp = report.created.replace(':', '').replace('-', '')
    slug = label.replace('/', '-')
    folder = repository.root.joinpath(REPORTS_DIRECTORY, report.kind, f'{stamp}-{slug}')
    folder.mkdir(parents=True, exist_ok=True)
    repository.register_exclusion()
    return folder.joinpath(REPORT_FILE)
