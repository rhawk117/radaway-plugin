"""Who may dispatch whom: the agents, and generated names that are none of them."""

import json

from hypothesis import strategies as st

PREFIX = 'radaway:'
REVIEWER = 'radaway:wasteland-physician'
NAVIGATOR = 'radaway:geiger-counter'
FIXER = 'radaway:liquidator'
RESEARCHER = 'radaway:ham-radio'
SILENT = (NAVIGATOR, FIXER, RESEARCHER)
AGENTS = (REVIEWER, *SILENT)
BARE_NAMES = frozenset(agent.removeprefix(PREFIX) for agent in AGENTS)
PAYLOAD_KEYS = frozenset(('agent_type', 'tool_input'))


def check_foreign(name: str) -> bool:
    return not name.startswith(PREFIX) and name not in BARE_NAMES


def check_other_than_navigator(name: str) -> bool:
    return name != NAVIGATOR


def check_not_json(text: str) -> bool:
    try:
        json.loads(text)
    except json.JSONDecodeError:
        return True
    return False


def check_not_a_payload_key(key: str) -> bool:
    return key not in PAYLOAD_KEYS


NAMES = st.from_regex(r'[a-z][a-z-]{2,14}(:[a-z][a-z-]{2,14})?', fullmatch=True)
FOREIGN = NAMES.filter(check_foreign)
CALLEES = st.one_of(st.sampled_from(AGENTS), FOREIGN)
REVIEWERS = st.sampled_from((REVIEWER, REVIEWER.removeprefix(PREFIX)))
UNREADABLE = st.one_of(
    st.text().filter(check_not_json),
    st.one_of(st.lists(st.integers()), st.integers(), st.text()).map(json.dumps),
    st.dictionaries(st.text().filter(check_not_a_payload_key), st.integers()).map(json.dumps),
)
