"""The hidden coupling report: the shared study tables in their order, then the hidden pairs."""

from typing import TYPE_CHECKING

from radaway_study.hidden_coupling.runs import DESIGN
from radaway_study.report import render_study
from radaway_study.tables import format_code, render_table

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.files import PackageFacts
    from radaway_study.hidden_coupling.listing import ListedPair, PairListing
    from radaway_study.results import StudyResults

JOINED = 'yes'
NOT_JOINED = 'no'


def render_listed_pair(pair: ListedPair) -> Sequence[str]:
    joined = JOINED if pair.joined else NOT_JOINED
    return (format_code(pair.first), format_code(pair.second), str(pair.together), joined)


def render_pair_listing(listing: PairListing) -> str:
    package = listing.package
    measured = format_code(package.measured)
    if not listing.pairs:
        return f'### {package.name}\n\n{package.name} has no hidden pair up to {measured}.'

    header = ('First module', 'Second module', 'Shared commits', 'Joined by imports')
    table = render_table(header, map(render_listed_pair, listing.pairs))
    intro = (
        f'The {len(listing.pairs)} hidden pairs of {package.name} that share the most '
        f'commits up to {measured}, ties broken by path.'
    )
    return f'### {package.name}\n\n{intro}\n\n{table}'


def render_pairs(listings: Sequence[PairListing]) -> str:
    sections = map(render_pair_listing, listings)
    return '## Hidden pairs\n\n' + '\n\n'.join(sections)


def render_report(
    facts: Sequence[PackageFacts], results: StudyResults, listings: Sequence[PairListing]
) -> str:
    study = render_study(DESIGN, facts, results)
    return f'{study}\n\n{render_pairs(listings)}\n'
