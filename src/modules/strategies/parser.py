"""Read winws2.exe arguments from Flowseal .bat strategy files (Flowseal 2.0.0+)."""

from __future__ import annotations

import re
from pathlib import Path

BAT_LINE_CONTINUATION = re.compile(r"\^\s*$")
ENGINE_EXE = "winws2.exe"
# Lua files that come with the zapret2 engine, not with Flowseal.
ENGINE_LUA_NAMES = ("zapret-lib.lua", "zapret-antidpi.lua")


def parse_bat_file(bat_path: Path) -> str:
    """Return the winws2.exe arguments of a strategy .bat with its placeholders kept.

    %BIN%, %LISTS%, %LUA%, %GameFilterTCP%, %GameFilterUDP%, %YoutubeWSOptions%
    and %YoutubeWSProfile% are resolved at launch (``resolve_strategy_args``).
    """
    text = bat_path.read_text(encoding="utf-8", errors="replace")
    capture = False
    chunks: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.replace("^!", "!")
        if not capture:
            lower = line.lower()
            if ENGINE_EXE not in lower:
                continue
            capture = True
            line = line[lower.index(ENGINE_EXE) + len(ENGINE_EXE) :].lstrip('"')
        line = BAT_LINE_CONTINUATION.sub("", line).strip()
        if line and not line.startswith("::"):
            chunks.append(line)
    if not capture:
        raise ValueError(f"No {ENGINE_EXE} invocation found in {bat_path.name}")
    args = " ".join(chunks).replace("%~dp0", "%ROOT%")
    return " ".join(args.split())


def list_strategy_bats(root: Path) -> list[Path]:
    bats = [
        p
        for p in root.glob("*.bat")
        if p.is_file() and not p.name.lower().startswith("service")
    ]
    return sorted(bats, key=lambda p: p.name.lower())


def convert_bat_to_strategy_text(bat_path: Path) -> str:
    args = parse_bat_file(bat_path)
    header = f"# source: {bat_path.name}\n"
    return header + args + "\n"


def read_strategy_args(strategy_path: Path) -> str:
    text = strategy_path.read_text(encoding="utf-8", errors="replace")
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if not lines:
        raise ValueError(f"Strategy file is empty: {strategy_path}")
    return " ".join(lines)


def _dir(path: Path, *, slash: bool = False) -> str:
    text = str(path).rstrip("\\/") + "\\"
    return text.replace("\\", "/") if slash else text


def resolve_strategy_args(
    args_template: str,
    *,
    bin_dir: Path,
    lists_dir: Path,
    user_lists_dir: Path,
    root_dir: Path,
    game_filter_tcp: str,
    game_filter_udp: str,
    lua_dir: Path | None = None,
    engine_lua_dir: Path | None = None,
    youtube_ws_options: str = "",
    youtube_ws_profile: str = "",
) -> str:
    """Substitute the placeholders of a Flowseal strategy.

    %LUA% is the Flowseal Lua of the version, except the zapret2 library that
    comes with the engine. Lua paths use forward slashes: winws2 drops
    backslashes in --lua-init.
    """
    result = args_template
    result = result.replace("%YoutubeWSOptions%", youtube_ws_options)
    result = result.replace("%YoutubeWSProfile%", youtube_ws_profile)
    if engine_lua_dir is not None:
        for name in ENGINE_LUA_NAMES:
            result = result.replace(f"%LUA%{name}", _dir(engine_lua_dir, slash=True) + name)
    replacements = {
        "%BIN%": _dir(bin_dir),
        "%LISTS%": _dir(lists_dir),
        "%ROOT%": _dir(root_dir),
        "%GameFilterTCP%": game_filter_tcp,
        "%GameFilterUDP%": game_filter_udp,
    }
    if lua_dir is not None:
        replacements["%LUA%"] = _dir(lua_dir, slash=True)
    for key, value in replacements.items():
        result = result.replace(key, value)

    for user_file in (
        "list-general-user.txt",
        "list-exclude-user.txt",
        "ipset-exclude-user.txt",
    ):
        src = str(user_lists_dir / user_file).replace("/", "\\")
        result = result.replace(f"{replacements['%LISTS%']}{user_file}", src)

    return " ".join(result.split())
