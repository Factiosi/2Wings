"""YouTube WS of Flowseal (service.bat, ``youtube_ws_status``): window size for googlevideo.com.

Flowseal strategies carry %YoutubeWSOptions% and %YoutubeWSProfile%; the mode
picks the ClientHello actions of the googlevideo profile.
"""

from __future__ import annotations

from src.core.settings import YoutubeWSMode

DEFAULT_MODE: YoutubeWSMode = "ws-disorder"

# Mode -> (ClientHello actions, global option).
_MODES: dict[str, tuple[str, str]] = {
    "ws-fake": (
        "--lua-desync=fake:blob=gz:tcp_seq=-10000:tcp_ack=-66000:ip_id=zero:repeats=5 "
        "--lua-desync=multidisorder:pos=1,midsld:ip_id=zero",
        "--blob=gz:0x00000000",
    ),
    "ws-disorder": ("--lua-desync=multidisorder:pos=1,midsld-1:ip_id=zero", ""),
    "ws-disorder2": ("--lua-desync=multidisorder:pos=1,sld+2,midsld+2,endhost-3:ip_id=zero", ""),
}


def youtube_ws_args(mode: str) -> tuple[str, str]:
    """Return (%YoutubeWSOptions%, %YoutubeWSProfile%) for the mode; empty when disabled."""
    if mode not in _MODES:
        return "", ""
    actions, extra = _MODES[mode]
    options = (
        '--wf-tcp-empty=1 --ipcache-hostname=1 '
        '--lua-init=@"%LUA%wssize-compensate.lua" --lua-init=@"%LUA%wssize-retry.lua"'
    )
    if extra:
        options = f"{options} {extra}"
    profile = (
        "--name=GooglevideoWS --filter-tcp=443 --hostlist-domains=googlevideo.com --payload=all "
        "--in-range=-s1 --lua-desync=wssize_first_retry --lua-desync=wssize_compensate --in-range=x "
        f"--lua-desync=wssize:wsize=1:scale=1 --payload=tls_client_hello {actions} --new"
    )
    return options, profile
