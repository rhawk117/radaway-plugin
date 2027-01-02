"""Markdown for a report: what was found, what it costs, what was decided."""

import itertools
from collections import Counter
from typing import TYPE_CHECKING

from radaway_core.report.domain import Status

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from radaway_core.report.domain import Finding, FunctionWeight, ReadingSummary, Report

BLANK = ''
LINE_BREAK = '\n'
LIST_JOIN = ', '
MISSING = '_Not recorded yet. The run is not finished until this section is filled._'
FENCE = '```'
PYTHON_FENCE = f'{FENCE}python'
NONE_FOUND = 'None.'
WHOLE_REPOSITORY = 'the repository'
NOTHING_CHANGED = 'nothing changed'
NO_NOTE = 'see the summary'
NO_FUNCTION = 'no function'
DOSIMETER_TITLE = '## Dosimeter'
FINDINGS_TITLE = '## Findings'
INSTRUCTIONS_TITLE = '## Instructions'
TOUCHED_TITLE = '## Fallout of the functions you touched'
EXPOSED_TITLE = '## Heaviest and most exposed functions'
EIGHT_COLUMNS = '|---|---|---|---|---|---|---|---|'
FIVE_COLUMNS = '|---|---|---|---|---|'
FINDINGS_HEADING = (
    '| id | status | owner | weight | rule or detector | principle (reach) | where '
    '| function (fallout) |'
)
ITEMS_HEADING = '| id | status | where | instruction | decision |'
FUNCTIONS_HEADING = (
    '| function | state | lines | direct tests | reachable tests '
    '| test and support lines | weight | gap |'
)
SURVEY_SCOPE = (
    '- Scope: the whole package, heaviest findings first, and the lowest fallout first among equal '
    'weights (code outside a function, and code in tests, counts the median fallout)'
)
WEIGHT_MEANING = (
    'Weight is the function plus the tests that call it and the fixtures, '
    'helpers and fakes those tests use: what a change to it drags along.'
)


def describe_scope(report: Report) -> str:
    if report.is_survey:
        return SURVEY_SCOPE

    if not report.is_judgement:
        return f'- Scope: {report.package or WHOLE_REPOSITORY}'

    listed = LIST_JOIN.join(f'`{file}`' for file in report.files) or NOTHING_CHANGED
    return f'- Changed files: {listed}'


def render_header(report: Report) -> Iterator[str]:
    revision = report.revision
    yield f'# {report.title}: {revision.branch}'
    yield BLANK
    yield f'- Repository: `{revision.repo}`'
    yield f'- Base `{revision.base}`, head `{revision.head}`, created {report.created}'
    if report.package:
        yield f'- Package `{report.package}`, tests `{report.tests}`'
    yield describe_scope(report)
    yield BLANK


def render_readings(readings: Mapping[str, ReadingSummary]) -> Iterator[str]:
    if not readings:
        return
    yield DOSIMETER_TITLE
    yield BLANK
    yield from (
        f'- {name}: {reading.dose} Gy ({reading.sickness}), weight {reading.weight} in '
        f'{reading.findings} findings over {reading.code_lines} code lines'
        for name, reading in readings.items()
    )
    yield BLANK


def count_statuses(findings: Sequence[Finding]) -> str:
    counts = Counter(finding.status for finding in findings)
    present = (status for status in Status if counts[status])
    return LIST_JOIN.join(f'{counts[status]} {status}' for status in present)


def describe_row(finding: Finding) -> str:
    enclosure = finding.enclosure
    return (
        f'| {finding.identifier} | {finding.status} | {finding.owner} | {finding.weight} '
        f'| {finding.kind} | {finding.principle} ({finding.reach}) | `{finding.place}` '
        f'| {enclosure.label} ({enclosure.weight}) |'
    )


def describe_item(finding: Finding) -> str:
    return (
        f'| {finding.identifier} | {finding.status} | `{finding.place}` '
        f'| {finding.summary} | {finding.decision.note} |'
    )


def render_finding(finding: Finding) -> Iterator[str]:
    enclosure = finding.enclosure
    tested = f'{enclosure.direct_tests} direct tests' if enclosure.function else NO_FUNCTION
    yield f'### {finding.identifier} · {finding.kind} · `{finding.place}`'
    yield BLANK
    yield finding.summary
    yield BLANK
    yield f'- Why it rots: {finding.note or NO_NOTE}'
    yield f'- Breaks: {finding.principle}; reach: {finding.reach}'
    yield f'- Owner: {finding.owner}; status: {finding.status}'
    yield f'- Fallout: {enclosure.label}, weight {enclosure.weight}, {tested}'
    if finding.decision.note:
        yield f'- Decision: {finding.decision.note}'
    yield BLANK
    if finding.excerpt:
        yield from (PYTHON_FENCE, finding.excerpt, FENCE, BLANK)


def render_findings(findings: Sequence[Finding]) -> Iterator[str]:
    yield from (FINDINGS_TITLE, BLANK)
    if not findings:
        yield from (NONE_FOUND, BLANK)
        return
    yield from (count_statuses(findings), BLANK, FINDINGS_HEADING, EIGHT_COLUMNS)
    yield from map(describe_row, findings)
    yield BLANK
    yield from itertools.chain.from_iterable(map(render_finding, findings))


def render_instructions(findings: Sequence[Finding]) -> Iterator[str]:
    yield from (INSTRUCTIONS_TITLE, BLANK, count_statuses(findings), BLANK)
    yield from (ITEMS_HEADING, FIVE_COLUMNS)
    yield from map(describe_item, findings)
    yield BLANK


def describe_function(weight: FunctionWeight) -> str:
    carried = weight.test_lines + weight.support_lines
    return (
        f'| `{weight.function}` | {weight.state} | {weight.lines} | {weight.direct_tests} '
        f'| {weight.reachable_tests} | {carried} | {weight.weight} | {weight.gap} |'
    )


def render_functions(report: Report) -> Iterator[str]:
    yield TOUCHED_TITLE if report.is_judgement else EXPOSED_TITLE
    yield BLANK
    if not report.functions:
        yield from (NONE_FOUND, BLANK)
        return
    yield from (WEIGHT_MEANING, BLANK, FUNCTIONS_HEADING, EIGHT_COLUMNS)
    yield from map(describe_function, report.functions)
    yield BLANK


def render_section(sections: Mapping[str, str], name: str) -> Iterator[str]:
    yield f'## {name.capitalize()}'
    yield BLANK
    yield sections.get(name) or MISSING
    yield BLANK


def render_sections(report: Report) -> Iterator[str]:
    extra = (name for name in report.sections if name not in report.required)
    names = itertools.chain(report.required, extra)
    rendered = map(render_section, itertools.repeat(report.sections), names)
    return itertools.chain.from_iterable(rendered)


def render_body(report: Report) -> Iterator[str]:
    if report.is_linter:
        return itertools.chain(render_sections(report), render_instructions(report.findings))

    if report.is_rule:
        return render_sections(report)

    functions = render_functions(report)
    return itertools.chain(functions, render_sections(report), render_findings(report.findings))


def render_notice(report: Report) -> Sequence[str]:
    if not (pending := report.list_with_status(Status.PENDING)):
        return ()
    return (f'**{len(pending)} item(s) await a decision.**', BLANK)


def render_report(report: Report) -> str:
    header = itertools.chain(render_header(report), render_readings(report.readings))
    lines = itertools.chain(header, render_notice(report), render_body(report))
    return LINE_BREAK.join(lines).rstrip() + LINE_BREAK
