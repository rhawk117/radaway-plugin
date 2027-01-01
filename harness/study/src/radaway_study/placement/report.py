"""The placement report: the shared study tables in their order, then the drift listing."""

from typing import TYPE_CHECKING

from radaway_study.placement.results import DESIGN
from radaway_study.report import render_study
from radaway_study.tables import format_code, render_table

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.files import PackageFacts
    from radaway_study.placement.listing import ListedModule, Listing
    from radaway_study.results import StudyResults


def render_listed_module(module: ListedModule) -> Sequence[str]:
    folders = ', '.join(
        f'{format_code(folder)} ({count})' for folder, count in module.importer_folders.items()
    )
    return (
        format_code(module.path),
        str(module.drift),
        format_code(module.common_folder),
        folders,
    )


def render_listing(listing: Listing) -> str:
    header = ('Module', 'Drift', 'Deepest common folder of importers', 'Importer folders')
    table = render_table(header, map(render_listed_module, listing.modules))
    intro = (
        f'The {len(listing.modules)} modules of {listing.package.name} with the highest drift at '
        f'{format_code(listing.package.counted_until)}, ties broken by path.'
    )
    return f'## Listing\n\n{intro}\n\n{table}'


def render_report(facts: Sequence[PackageFacts], results: StudyResults, listing: Listing) -> str:
    study = render_study(DESIGN, facts, results)
    return f'{study}\n\n{render_listing(listing)}\n'
