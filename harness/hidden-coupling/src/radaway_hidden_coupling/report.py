"""The hidden coupling report: the shared study tables in their order, then the hidden pairs."""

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

from radaway_hidden_coupling.runs import DESIGN

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.files import PackageFacts
    from radaway_study.results import StudyResults

    from radaway_hidden_coupling.listing import ListedPair, PairListing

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
    sections = (
        render_headline(DESIGN, results.main.formulas),
        render_verdicts(DESIGN.formulas, results.main.formulas),
        render_support(DESIGN, results.main),
        render_correlations(DESIGN.controls, results.main),
        render_packages(DESIGN, facts, results.main),
        render_extras(DESIGN, results.extras),
        render_pairs(listings),
    )
    return '\n\n'.join(sections) + '\n'
