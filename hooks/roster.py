# /// script
# requires-python = ">=3.14"
# ///
"""PreToolUse hook on the Agent tool: refuses a radaway agent's dispatch outside its roster.

The primary, which is the session, may dispatch every agent. The wasteland-physician reviewer may
dispatch only the geiger-counter navigator, because a reviewer that dispatches a fixer is grading
itself. The navigator, the liquidator and the ham-radio dispatch nobody. A dispatch of an agent that
is not radaway's, or by a caller that is not radaway's, is left alone. On input it cannot
read, the hook allows.
"""

import json
import sys
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping

PREFIX = 'radaway:'

type Team = frozenset[str]
type Teams = Mapping[str, Team]


def create_teams() -> dict[str, Team]:
    return {
        f'{PREFIX}wasteland-physician': frozenset({f'{PREFIX}geiger-counter'}),
        f'{PREFIX}geiger-counter': frozenset(),
        f'{PREFIX}liquidator': frozenset(),
        f'{PREFIX}ham-radio': frozenset(),
    }


@dataclass(slots=True, kw_only=True, frozen=True)
class Dispatch:
    caller: str | None
    callee: str | None


@dataclass(slots=True, kw_only=True, frozen=True)
class Refusal:
    caller: str
    callee: str
    team: Team

    @property
    def reason(self) -> str:
        refused = f'so the dispatch of {self.callee} was refused'
        advice = 'If the work needs that agent, say so in your report and let your caller decide.'
        if not self.team:
            return f'{self.caller} dispatches no agents, {refused}. {advice}'

        allowed = ', '.join(sorted(self.team))
        return f'{self.caller} may dispatch only {allowed}, {refused}. {advice}'

    def describe_denial(self) -> str:
        decision = {
            'hookEventName': 'PreToolUse',
            'permissionDecision': 'deny',
            'permissionDecisionReason': self.reason,
        }
        return json.dumps({'hookSpecificOutput': decision})


@dataclass(slots=True, kw_only=True, frozen=True)
class RosterPolicy:
    dispatch: Dispatch
    teams: Teams = field(default_factory=create_teams)

    @property
    def caller(self) -> str:
        bare = (self.dispatch.caller or '').removeprefix(PREFIX)
        name = f'{PREFIX}{bare}'
        return name if name in self.teams else ''

    def get_dispatch_problem(self) -> Refusal | None:
        caller = self.caller
        callee = self.dispatch.callee or ''
        if not caller or not callee:
            return None

        team = self.teams[caller]
        if callee in team:
            return None

        return Refusal(caller=caller, callee=callee, team=team)


def read_text(record: object, key: str) -> str | None:
    if not isinstance(record, dict):
        return None

    value = record.get(key)
    if isinstance(value, str):
        return value

    return None


def read_dispatch(payload: object) -> Dispatch:
    tool_input = payload.get('tool_input') if isinstance(payload, dict) else None
    return Dispatch(
        caller=read_text(payload, 'agent_type'),
        callee=read_text(tool_input, 'subagent_type'),
    )


def answer_dispatch(text: str) -> str:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return ''

    policy = RosterPolicy(dispatch=read_dispatch(payload))
    refusal = policy.get_dispatch_problem()
    return refusal.describe_denial() if refusal else ''


def main() -> int:
    if answer := answer_dispatch(sys.stdin.read()):
        print(answer)

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
