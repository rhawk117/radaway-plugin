"""The text pieces every study table is built from: scores, shares, code spans and Markdown rows."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from radaway_study.scores import Combined, Score

NO_SCORE = 'no score'


def format_score(score: Score) -> str:
    return NO_SCORE if score is None else f'{score:z.3f}'


def format_range(combined: Combined | None) -> str:
    if combined is None:
        return NO_SCORE

    average = format_score(combined.average)
    return f'{average} ({format_score(combined.low)} to {format_score(combined.high)})'


def format_share(count: int, total: int) -> str:
    return f'{count / total:.1%}' if total else 'no files'


def format_code(text: str) -> str:
    return f'`{text}`'


def join_labels(labels: Sequence[str]) -> str:
    *leading, last = labels
    return f'{", ".join(leading)} and {last}' if leading else last


def format_sentence(text: str) -> str:
    head, tail = text[:1], text[1:]
    return head.upper() + tail


def render_row(cells: Sequence[str]) -> str:
    return f'| {" | ".join(cells)} |'


def render_table(header: Sequence[str], body: Iterable[Sequence[str]]) -> str:
    divider = ['---'] * len(header)
    return '\n'.join(map(render_row, (header, divider, *body)))
