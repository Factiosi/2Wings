"""Winws launch specification types and argv tokenization."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class WinwsLaunchSpec:
    exe: Path
    argv: list[str]
    cwd: Path
    strategy_name: str
    strategy_id: str


def tokenize_winws_args(args: str) -> list[str]:
    """Split like the Windows command line: spaces outside quotes separate, quotes are dropped.

    ``--hostlist="C:/Program Files/list.txt"`` and ``--lua-init=@"C:/x y/a.lua"``
    stay one argument each.
    """
    tokens: list[str] = []
    current: list[str] = []
    started = False
    in_quotes = False
    for ch in args:
        if ch == '"':
            in_quotes = not in_quotes
            started = True
        elif ch.isspace() and not in_quotes:
            if started:
                tokens.append("".join(current))
                current, started = [], False
        else:
            current.append(ch)
            started = True
    if started:
        tokens.append("".join(current))
    return tokens
