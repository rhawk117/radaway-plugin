"""The placement report: the shared study tables in their order, then the drift listing."""

from typing import TYPE_CHECKING

from radaway_study.report import (
    render_correlations,
    render_extras,
    render_headline,
    render_packages,
    render_support,
    render_verdicts,
)
from radaway_study.tables import format_code, render_table

from radaway_placement.results import DESIGN

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.files import PackageFacts
    from radaway_study.results import StudyResults

    from radaway_placement.listing import ListedModule, Listing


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
    sections = (
        render_headline(DESIGN, results.main.formulas),
        render_verdicts(DESIGN.formulas, results.main.formulas),
        render_support(DESIGN, results.main),
        render_correlations(DESIGN.controls, results.main),
        render_packages(DESIGN, facts, results.main),
        render_extras(DESIGN, results.extras),
        render_listing(listing),
    )
    return '\n\n'.join(sections) + '\n'
