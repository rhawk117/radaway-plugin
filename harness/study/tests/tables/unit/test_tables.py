"""The text pieces of a table: missing scores, shares, code spans and joined labels."""

from radaway_study.scores import Combined
from radaway_study.tables import (
    NO_SCORE,
    format_code,
    format_range,
    format_score,
    format_sentence,
    format_share,
    join_labels,
    render_table,
)


class TestFormatting:
    def test_a_missing_score_prints_the_placeholder(self) -> None:
        assert format_score(None) == NO_SCORE

    def test_a_score_prints_three_decimals(self) -> None:
        assert format_score(0.5) == '0.500'

    def test_a_negative_zero_prints_without_a_sign(self) -> None:
        assert format_score(-0.0001) == '0.000'

    def test_a_missing_range_prints_no_score(self) -> None:
        assert format_range(None) == NO_SCORE

    def test_a_range_prints_its_average_between_its_ends(self) -> None:
        combined = Combined(average=0.5, low=0.25, high=0.75)

        assert format_range(combined) == '0.500 (0.250 to 0.750)'

    def test_a_share_of_nothing_says_no_files(self) -> None:
        assert format_share(0, 0) == 'no files'

    def test_a_share_prints_a_percentage(self) -> None:
        assert format_share(1, 4) == '25.0%'

    def test_code_sits_in_backticks(self) -> None:
        assert format_code('a/b') == '`a/b`'


class TestFormatSentence:
    def test_only_the_first_letter_changes(self) -> None:
        assert format_sentence('code LINES') == 'Code LINES'

    def test_an_empty_text_stays_empty(self) -> None:
        assert not format_sentence('')


class TestJoinLabels:
    def test_one_label_stands_alone(self) -> None:
        assert join_labels(('code lines',)) == 'code lines'

    def test_two_labels_are_joined_by_a_conjunction(self) -> None:
        assert join_labels(('code lines', 'importer count')) == 'code lines and importer count'

    def test_three_labels_use_commas_then_a_conjunction(self) -> None:
        assert join_labels(('a', 'b', 'c')) == 'a, b and c'


class TestRenderTable:
    def test_the_table_has_a_header_a_divider_then_rows(self) -> None:
        text = render_table(('A', 'B'), (('1', '2'),))

        assert text == '| A | B |\n| --- | --- |\n| 1 | 2 |'
