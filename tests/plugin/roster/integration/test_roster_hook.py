"""hooks/roster.py asked in this process, the shell hook that runs it as a child, and its wiring."""

from typing import TYPE_CHECKING

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.plugin.roster.cases import (
    AGENTS,
    CALLEES,
    FOREIGN,
    NAVIGATOR,
    REVIEWERS,
    SILENT,
    UNREADABLE,
    check_other_than_navigator,
)
from tests.plugin.roster.hook import (
    BROKEN_UV,
    STUCK_UV,
    DispatchHook,
    create_failing_hook,
    read_decision,
)

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_testkit.children import Finished

    from tests.plugin.roster.hook import RosterHook

DENY = 'deny'
REFUSED = 2


def check_left_alone(finished: Finished) -> bool:
    return finished.code == 0 and not finished.out and not finished.err


class TestRosterHook:
    def assert_denied_by_name(self, answer: str, callee: str) -> None:
        decision = read_decision(answer)
        assert decision.permission_decision == DENY
        assert callee in decision.permission_decision_reason

    @given(callee=CALLEES)
    def test_the_primary_may_dispatch_anyone(self, roster_hook: RosterHook, callee: str) -> None:
        assert not roster_hook.dispatch(None, callee)

    @given(caller=FOREIGN, callee=CALLEES)
    def test_a_caller_outside_the_plugin_is_left_alone(
        self, roster_hook: RosterHook, caller: str, callee: str
    ) -> None:
        assert not roster_hook.dispatch(caller, callee)

    @given(reviewer=REVIEWERS)
    def test_the_reviewer_may_dispatch_the_navigator(
        self, roster_hook: RosterHook, reviewer: str
    ) -> None:
        assert not roster_hook.dispatch(reviewer, NAVIGATOR)

    @given(reviewer=REVIEWERS, callee=CALLEES.filter(check_other_than_navigator))
    def test_the_reviewer_is_denied_anyone_else_by_name(
        self, roster_hook: RosterHook, reviewer: str, callee: str
    ) -> None:
        self.assert_denied_by_name(roster_hook.dispatch(reviewer, callee), callee)

    @given(caller=st.sampled_from(SILENT), callee=CALLEES)
    def test_a_silent_agent_is_denied_every_dispatch_by_name(
        self, roster_hook: RosterHook, caller: str, callee: str
    ) -> None:
        self.assert_denied_by_name(roster_hook.dispatch(caller, callee), callee)

    @given(text=UNREADABLE)
    def test_unreadable_input_is_allowed(self, roster_hook: RosterHook, text: str) -> None:
        assert not roster_hook.answer(text)


@pytest.fixture(scope='session')
def broken_hook(repository_root: Path, tmp_path_factory: pytest.TempPathFactory) -> DispatchHook:
    return create_failing_hook(repository_root, tmp_path_factory.mktemp('broken'), BROKEN_UV)


class TestDispatchHook:
    @pytest.fixture
    def dispatch_hook(self, repository_root: Path) -> DispatchHook:
        return DispatchHook(root=repository_root)

    @pytest.fixture
    def stuck_hook(self, repository_root: Path, tmp_path: Path) -> DispatchHook:
        return create_failing_hook(repository_root, tmp_path, STUCK_UV)

    def test_the_wiring_runs_this_script(
        self, roster_hook: RosterHook, dispatch_hook: DispatchHook
    ) -> None:
        assert roster_hook.wired_script == str(dispatch_hook.script)

    def test_the_roster_decision_reaches_claude_code(self, dispatch_hook: DispatchHook) -> None:
        finished = dispatch_hook.dispatch(NAVIGATOR, NAVIGATOR)
        decision = read_decision(finished.out)
        assert decision.permission_decision == DENY

    def test_an_allowed_dispatch_is_left_alone(self, dispatch_hook: DispatchHook) -> None:
        assert check_left_alone(dispatch_hook.dispatch(None, NAVIGATOR))

    def test_unreadable_input_is_left_alone(self, dispatch_hook: DispatchHook) -> None:
        assert check_left_alone(dispatch_hook.send('not json'))

    @given(caller=st.sampled_from(AGENTS), callee=CALLEES)
    def test_a_broken_roster_refuses_every_radaway_agent(
        self, broken_hook: DispatchHook, caller: str, callee: str
    ) -> None:
        finished = broken_hook.dispatch(caller, callee)
        assert finished.code == REFUSED
        assert 'refused' in finished.err

    @given(caller=st.one_of(st.none(), FOREIGN), callee=CALLEES)
    def test_a_broken_roster_lets_everyone_else_through(
        self, broken_hook: DispatchHook, caller: str | None, callee: str
    ) -> None:
        finished = broken_hook.dispatch(caller, callee)
        assert finished.code == 0
        assert 'not checked' in finished.err

    def test_a_stuck_roster_is_cut_off_with_a_refusal(self, stuck_hook: DispatchHook) -> None:
        assert stuck_hook.dispatch(NAVIGATOR, NAVIGATOR).code == REFUSED
