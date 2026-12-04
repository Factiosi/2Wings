"""Prepare winws2 arguments: the zapret2 Lua library and 2Wings's TLS watch.

Flowseal publishes strategies for winws2 since 2.0.0, so the arguments are used
as written. Old winws1 options are rejected instead of being run with changed meaning.
"""

from __future__ import annotations

from pathlib import Path

LUA_SCRIPTS = ("zapret-lib.lua", "zapret-antidpi.lua")


class StrategyArgsError(ValueError):
    """The arguments are not winws2 ones."""


def _split(token: str) -> tuple[str, str | None]:
    body = token[2:]
    key, sep, value = body.partition("=")
    return key, (value if sep else None)


def prepare_argv(argv: list[str], *, lua_dir: Path) -> list[str]:
    """Return winws2 arguments with the zapret2 Lua library loaded first."""
    legacy = sorted({_split(token)[0] for token in argv if token.startswith("--dpi-desync")})
    if legacy:
        raise StrategyArgsError(f"Опции winws1 не поддерживаются: {', '.join('--' + key for key in legacy)}")
    loaded = {Path(token.partition("=@")[2]).name.lower() for token in argv if token.startswith("--lua-init=@")}
    missing = [f"--lua-init=@{lua_dir / name}" for name in LUA_SCRIPTS if name not in loaded]
    return [*missing, *argv]


TLS_WATCH_FUNCTION = "twowings_tls_watch"
# Inbound replies that mean "the server could not parse our ClientHello":
# a plaintext fatal TLS alert (record 0x15, version 3.x, length 2, level 2) or a
# plain "HTTP/" answer from a non-HTTP port. Only these packets are diverted,
# so watching costs nothing on normal traffic.
TLS_ALERT_FILTER = (
    "inbound and tcp and tcp.PayloadLength >= 5 and ("
    "(tcp.PayloadLength >= 7 and tcp.Payload[0] == 21 and tcp.Payload[1] == 3 "
    "and tcp.Payload[3] == 0 and tcp.Payload[4] == 2 and tcp.Payload[5] == 2)"
    " or (tcp.SrcPort != 80 and tcp.Payload[0] == 72 and tcp.Payload[1] == 84 "
    "and tcp.Payload[2] == 84 and tcp.Payload[3] == 80 and tcp.Payload[4] == 47))"
)
_HOSTLIST_EXCLUDE = ("--hostlist-exclude=", "--hostlist-exclude-domains=")


def _split_profiles(argv: list[str]) -> list[list[str]]:
    profiles: list[list[str]] = [[]]
    for token in argv:
        if token == "--new" or token.startswith("--new="):
            profiles.append([token])
        else:
            profiles[-1].append(token)
    return profiles


def _imports(profile: list[str]) -> list[str]:
    return [_split(token)[1] or "" for token in profile if token.startswith("--import=")]


def inject_tls_watch(argv: list[str], *, script: Path, writable_dir: Path) -> list[str]:
    """Put twowings_tls_watch into every working profile and divert inbound TLS alerts.

    Templates (``--template``) are left as they are. ``--import`` replaces the
    profile settings, so the watch goes after the last import. A profile that
    cannot exclude by hostname (no --hostlist-exclude of its own or from an
    imported template, e.g. the game filter on ipset) reports the server address.
    """
    result = [
        f"--writable={writable_dir}",
        f"--wf-raw-part={TLS_ALERT_FILTER}",
    ]
    excluding_templates: set[str] = set()
    for index, profile in enumerate(_split_profiles(argv)):
        has_exclude = any(token.startswith(_HOSTLIST_EXCLUDE) for token in profile) or any(
            name in excluding_templates for name in _imports(profile)
        )
        templates = [token for token in profile if token == "--template" or token.startswith("--template=")]
        if templates:
            if has_exclude:
                excluding_templates.update(_split(token)[1] or "" for token in templates)
            result += profile
            continue
        start = 1 if index else 0
        imports = [i for i, token in enumerate(profile) if token.startswith("--import=")]
        if imports:
            start = imports[-1] + 1
        watch = f"--lua-desync={TLS_WATCH_FUNCTION}" + ("" if has_exclude else ":exclude=ip")
        result += [*profile[:start], "--out-range=x", "--in-range=a", watch, "--in-range=x", "--out-range=a", *profile[start:]]
    last_init = max((i for i, token in enumerate(result) if token.startswith("--lua-init=")), default=-1)
    result.insert(last_init + 1, f"--lua-init=@{script}")
    return result
