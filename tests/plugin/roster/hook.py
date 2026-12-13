"""Runs the roster hook as Claude Code does: one JSON payload on standard input."""

import json
import os
import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from radaway_testkit.children import ChildRunner

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_testkit.children import Finished

PLUGIN_ROOT = '${CLAUDE_PLUGIN_ROOT}'
BROKEN_UV = '#!/bin/sh\nexit 3\n'
STUCK_UV = '#!/bin/sh\nexec sleep 30\n'


def create_payload(caller: str | None, callee: object) -> dict[str, object]:
    payload: dict[str, object] = {
        'hook_event_name': 'PreToolUse',
        'tool_name': 'Agent',
        'tool_input': {'subagent_type': callee, 'prompt': 'look it up'},
    }
    if caller is not None:
        payload['agent_type'] = caller
    return payload


@dataclass(slots=True, kw_only=True, frozen=True)
class RosterHook:
    root: Path

    @property
    def script(self) -> Path:
        return self.root.joinpath('hooks', 'roster.py')

    @property
    def wiring(self) -> dict[str, Any]:
        text = self.root.joinpath('hooks', 'hooks.json').read_text(encoding='utf-8')
        wiring: dict[str, Any] = json.loads(text)
        return wiring

    @property
    def wired_script(self) -> str:
        (group,) = self.wiring['hooks']['PreToolUse']
        (hook,) = group['hooks']
        return hook['args'][-1].replace(PLUGIN_ROOT, str(self.root))

    def send(self, text: str) -> Finished:
        return ChildRunner(cwd=self.root).run(sys.executable, str(self.script), stdin=text)

    def dispatch(self, caller: str | None, callee: object) -> Finished:
        return self.send(json.dumps(create_payload(caller, callee)))


@dataclass(slots=True, kw_only=True, frozen=True)
class DispatchHook:
    root: Path
    tools: Path | None = None

    @property
    def script(self) -> Path:
        return self.root.joinpath('hooks', 'dispatch-hook.sh')

    @property
    def environment(self) -> dict[str, str]:
        inherited = {**os.environ, 'RADAWAY_DISPATCH_SECONDS': '20'}
        if self.tools is None:
            return inherited

        searched = os.pathsep.join((str(self.tools), os.environ['PATH']))
        return {**inherited, 'PATH': searched, 'RADAWAY_DISPATCH_SECONDS': '1'}

    def dispatch(self, caller: str | None, callee: object) -> Finished:
        runner = ChildRunner(cwd=self.root, env=self.environment)
        payload = json.dumps(create_payload(caller, callee))
        return runner.run('sh', str(self.script), stdin=payload)


def create_failing_hook(root: Path, tools: Path, uv_script: str) -> DispatchHook:
    launcher = tools.joinpath('uv')
    launcher.write_text(uv_script, encoding='utf-8')
    launcher.chmod(0o755)
    return DispatchHook(root=root, tools=tools)


def read_decision(finished: Finished) -> dict[str, str]:
    decision: dict[str, str] = json.loads(finished.out)['hookSpecificOutput']
    return decision
