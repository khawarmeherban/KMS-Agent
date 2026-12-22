from collections.abc import Callable
from dataclasses import dataclass


def ignore_token(_: str) -> None:
    pass


def ignore_tool_start(_: str, __: dict) -> None:
    pass


def ignore_tool_end(_: str, __: str) -> None:
    pass


def ignore_complete(_: str) -> None:
    pass


@dataclass
class AgentCallbacks:
    on_token: Callable[[str], None] = ignore_token
    on_tool_call_start: Callable[[str, dict], None] = ignore_tool_start
    on_tool_call_end: Callable[[str, str], None] = ignore_tool_end
    on_complete: Callable[[str], None] = ignore_complete
