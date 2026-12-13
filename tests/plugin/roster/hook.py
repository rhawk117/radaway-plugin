"""Runs the roster on one JSON payload: its script in this process, the shell hook as a child."""

import io
import json
import os
import runpy
import stat
import sys
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_testkit.children import ChildRunner, Finished

if TYPE_CHECKING:
    from pathlib import Path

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


class Decision(msgspec.Struct, frozen=True, kw_only=True, rename='camel'):
    permission_decision: str
    permission_decision_reason: str


class HookAnswer(msgspec.Struct, frozen=True, kw_only=True, rename='camel'):
    hook_specific_output: Decision


class CommandHook(msgspec.Struct, frozen=True, kw_only=True):
    args: tuple[str, ...]


class HookGroup(msgspec.Struct, frozen=True, kw_only=True):
    hooks: tuple[CommandHook, ...]


class HookEvents(msgspec.Struct, frozen=True, kw_only=True, rename='pascal'):
    pre_tool_use: tuple[HookGroup, ...]


class HookManifest(msgspec.Struct, frozen=True, kw_only=True):
    hooks: HookEvents


@dataclass(slots=True, kw_only=True, frozen=True)
class RosterHook:
    root: Path

    @property
    def script(self) -> Path:
        return self.root.joinpath('hooks', 'roster.py')

    @property
    def wiring(self) -> HookEvents:
        text = self.root.joinpath('hooks', 'hooks.json').read_bytes()
        return msgspec.json.decode(text, type=HookManifest).hooks

    @property
    def wired_script(self) -> str:
        (group,) = self.wiring.pre_tool_use
        (hook,) = group.hooks
        return hook.args[-1].replace(PLUGIN_ROOT, str(self.root))

    def send(self, text: str) -> Finished:
        out = io.StringIO()
        err = io.StringIO()
        with pytest.MonkeyPatch.context() as patch, redirect_stdout(out), redirect_stderr(err):
            patch.setattr(sys, 'stdin', io.StringIO(text))
            with pytest.raises(SystemExit) as stopped:
                runpy.run_path(str(self.script), run_name='__main__')
        code = msgspec.convert(stopped.value.code, int)
        return Finished(code=code, out=out.getvalue(), err=err.getvalue())

    def dispatch(self, caller: str | None, callee: object) -> Finished:
        payload = create_payload(caller, callee)
        return self.send(json.dumps(payload))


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
    launcher.chmod(stat.S_IRWXU)
    return DispatchHook(root=root, tools=tools)


def read_decision(text: str) -> Decision:
    answer = msgspec.json.decode(text, type=HookAnswer)
    return answer.hook_specific_output
