"""The JSON a Claude Code hook reads on standard input and writes back."""

from typing import Literal

import msgspec


class ToolInput(msgspec.Struct, frozen=True, kw_only=True):
    file_path: str = ''
    content: str = ''
    old_string: str = ''
    new_string: str = ''


class HookInput(msgspec.Struct, frozen=True, kw_only=True):
    tool_name: str
    tool_input: ToolInput
    cwd: str = ''


class HookOutput(msgspec.Struct, frozen=True, kw_only=True, rename='camel'): ...


class ContextOutput(HookOutput, frozen=True, kw_only=True):
    additional_context: str
    hook_event_name: Literal['PostToolUse'] = 'PostToolUse'


class PermissionOutput(HookOutput, frozen=True, kw_only=True):
    permission_decision_reason: str
    hook_event_name: Literal['PreToolUse'] = 'PreToolUse'
    permission_decision: Literal['ask'] = 'ask'


class HookResponse(HookOutput, frozen=True, kw_only=True):
    hook_specific_output: ContextOutput | PermissionOutput


def create_context_response(text: str) -> HookResponse:
    return HookResponse(hook_specific_output=ContextOutput(additional_context=text))


def create_permission_response(reason: str) -> HookResponse:
    output = PermissionOutput(permission_decision_reason=reason)
    return HookResponse(hook_specific_output=output)
