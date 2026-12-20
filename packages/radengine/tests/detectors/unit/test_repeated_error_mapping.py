"""Handlers that translate the same exception into the same error are reported together."""

from typing import TYPE_CHECKING

from hypothesis import given
from hypothesis import strategies as st
from radaway_radengine.detectors.domain import Limits
from radaway_radengine.detectors.duplication import RepeatedErrorMapping
from radaway_testkit.corpora import build_corpus

if TYPE_CHECKING:
    from radaway_radengine.detectors.domain import Finding

CAUGHT = st.from_regex(r'[A-Z][a-z]{2,8}', fullmatch=True)
RAISED = st.from_regex(r'[A-Z][a-z]{2,8}Error', fullmatch=True)
MESSAGE = st.from_regex(r'[a-z]{3,8}', fullmatch=True)
CAUSE = st.from_regex(r'cause_[a-z]{1,6}', fullmatch=True)
PATH = 'src/pkg/mod.py'
HANDLERS = 2
FIRST_HANDLER = 5
SECOND_HANDLER = 12

TRANSLATING_TWICE = """
def first():
    try:
        load()
    except {caught}:
        raise {raised}()


def second():
    try:
        fetch()
    except {caught}:
        raise {raised}()
"""

MESSAGING_TWICE = """
def first():
    try:
        load()
    except {caught}:
        raise {raised}({first!r})


def second():
    try:
        fetch()
    except {caught}:
        raise {raised}({second!r})
"""

KEYWORDS_TWICE = """
def first():
    try:
        load()
    except {caught}:
        raise {raised}(message={first!r})


def second():
    try:
        fetch()
    except {caught}:
        raise {raised}(message={second!r})
"""

KEYWORDS_TWICE_AMONG_OTHERS = """
def first():
    try:
        load()
    except {caught}:
        raise {raised}(message={shared!r})


def second():
    try:
        fetch()
    except {caught}:
        raise {raised}(message={shared!r})


def third():
    try:
        store()
    except {caught}:
        raise {raised}(message={other!r})
"""

CAUSING_TWICE = """
def first():
    try:
        load()
    except {caught}:
        raise {raised}() from {first}


def second():
    try:
        fetch()
    except {caught}:
        raise {raised}() from {second}
"""

RERAISING_TWICE = """
def first():
    try:
        load()
    except {caught}:
        raise


def second():
    try:
        fetch()
    except {caught}:
        raise
"""


class TestRepeatedErrorMapping:
    detector = RepeatedErrorMapping(limits=Limits())

    def find_mappings(self, text: str) -> list[Finding]:
        corpus = build_corpus({PATH: text})
        return list(self.detector.find_problems(corpus))

    @given(caught=CAUGHT, raised=RAISED)
    def test_two_handlers_translating_the_same_pair_are_reported_together(
        self, caught: str, raised: str
    ) -> None:
        text = TRANSLATING_TWICE.format(caught=caught, raised=raised)
        [finding] = self.find_mappings(text)
        assert finding.measure == HANDLERS

    @given(caught=CAUGHT, raised=RAISED)
    def test_the_report_names_every_site_of_the_pair(self, caught: str, raised: str) -> None:
        text = TRANSLATING_TWICE.format(caught=caught, raised=raised)
        [finding] = self.find_mappings(text)
        assert len(finding.sites) == HANDLERS

    @given(caught=CAUGHT, raised=RAISED)
    def test_the_report_names_the_line_of_each_handler(self, caught: str, raised: str) -> None:
        text = TRANSLATING_TWICE.format(caught=caught, raised=raised)
        [finding] = self.find_mappings(text)
        lines = {site.line for site in finding.sites}
        assert lines == {FIRST_HANDLER, SECOND_HANDLER}

    @given(caught=CAUGHT, raised=RAISED, message=MESSAGE)
    def test_handlers_raising_the_same_message_are_reported_together(
        self, caught: str, raised: str, message: str
    ) -> None:
        text = MESSAGING_TWICE.format(caught=caught, raised=raised, first=message, second=message)
        [finding] = self.find_mappings(text)
        assert finding.measure == HANDLERS

    @given(
        caught=CAUGHT,
        raised=RAISED,
        messages=st.lists(MESSAGE, min_size=2, max_size=2, unique=True),
    )
    def test_handlers_raising_different_messages_are_not_reported(
        self, caught: str, raised: str, messages: list[str]
    ) -> None:
        first, second = messages
        text = MESSAGING_TWICE.format(caught=caught, raised=raised, first=first, second=second)
        assert not self.find_mappings(text)

    @given(caught=CAUGHT, raised=RAISED, message=MESSAGE)
    def test_handlers_raising_the_same_keyword_arguments_are_reported_together(
        self, caught: str, raised: str, message: str
    ) -> None:
        text = KEYWORDS_TWICE_AMONG_OTHERS.format(
            caught=caught, raised=raised, shared=message, other=f'{message} again'
        )
        [finding] = self.find_mappings(text)
        assert finding.measure == HANDLERS

    @given(
        caught=CAUGHT,
        raised=RAISED,
        messages=st.lists(MESSAGE, min_size=2, max_size=2, unique=True),
    )
    def test_handlers_raising_different_keyword_values_are_not_reported(
        self, caught: str, raised: str, messages: list[str]
    ) -> None:
        first, second = messages
        text = KEYWORDS_TWICE.format(caught=caught, raised=raised, first=first, second=second)
        assert not self.find_mappings(text)

    @given(
        caught=CAUGHT,
        raised=RAISED,
        causes=st.lists(CAUSE, min_size=2, max_size=2, unique=True),
    )
    def test_handlers_differing_only_in_their_from_cause_are_reported_together(
        self, caught: str, raised: str, causes: list[str]
    ) -> None:
        first, second = causes
        text = CAUSING_TWICE.format(caught=caught, raised=raised, first=first, second=second)
        [finding] = self.find_mappings(text)
        assert finding.measure == HANDLERS

    @given(caught=CAUGHT)
    def test_a_handler_that_re_raises_without_translating_is_not_reported(
        self, caught: str
    ) -> None:
        assert not self.find_mappings(RERAISING_TWICE.format(caught=caught))
