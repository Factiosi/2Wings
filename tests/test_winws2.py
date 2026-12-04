from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.kernel.launch_spec import tokenize_winws_args
from src.modules.strategies.parser import parse_bat_file, resolve_strategy_args
from src.modules.strategies.winws2 import StrategyArgsError, inject_tls_watch, prepare_argv
from src.modules.strategies.youtube_ws import youtube_ws_args

LUA = Path(r"C:\Program Files\2Wings\lua")
FLOWSEAL_LUA = Path(r"C:\Users\A B\AppData\Roaming\2Wings\strategies\flowseal\2.0.0\lua")

# Shortened general.bat of Flowseal 2.0.0.
BAT = r"""@echo off
call service.bat load_youtube_ws
set "BIN=%~dp0bin\"
set "LISTS=%~dp0lists\"
set "LUA=%~dp0lua\"
cd /d %BIN%

start "zapret: %~n0" /min "%BIN%winws2.exe" --wf-tcp-out=80,443,%GameFilterTCP% --wf-udp-out=443,%GameFilterUDP% %YoutubeWSOptions% ^

--lua-init=@"%LUA%blobs.lua" ^
--lua-init=@"%LUA%zapret-lib.lua" ^
--lua-init=@"%LUA%zapret-antidpi.lua" ^

--template=i ^
--ipset-exclude="%LISTS%ipset-exclude.txt" --ipset-exclude="%LISTS%ipset-exclude-user.txt" ^
--new ^

--template=h ^
--hostlist-exclude="%LISTS%list-exclude.txt" --hostlist-exclude="%LISTS%list-exclude-user.txt" ^
--import=i ^
--new ^

%YoutubeWSProfile% ^
--name="Domain TLS" ^
--filter-tcp=80,443 ^
--hostlist="%LISTS%list-general.txt" ^
--import=h ^
--payload=tls_client_hello,http_req ^
--lua-desync=multisplit:pos=1:seqovl=568:seqovl_pattern=tls_4pda ^
--new ^

--name="GameFilter UDP" ^
--filter-udp=%GameFilterUDP% ^
--ipset="%LISTS%ipset-all.txt" ^
--import=i ^
--out-range=-n2 ^
--lua-desync=fake:blob=ACTIVE_GAME:repeats=12:payload=all
"""


def resolve(args: str, ws_mode: str = "ws-disorder") -> list[str]:
    options, profile = youtube_ws_args(ws_mode)
    text = resolve_strategy_args(
        args,
        bin_dir=Path(r"C:\D\bin"),
        lists_dir=Path(r"C:\D\lists"),
        user_lists_dir=Path(r"C:\D\user_lists"),
        root_dir=Path(r"C:\P"),
        game_filter_tcp="1024-65535",
        game_filter_udp="12",
        lua_dir=FLOWSEAL_LUA,
        engine_lua_dir=LUA,
        youtube_ws_options=options,
        youtube_ws_profile=profile,
    )
    return tokenize_winws_args(text)


class FlowsealBatTests(unittest.TestCase):
    def setUp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "general.bat"
            path.write_text(BAT, encoding="utf-8")
            self.args = parse_bat_file(path)

    def test_arguments_start_after_winws2_and_keep_placeholders(self) -> None:
        self.assertTrue(self.args.startswith("--wf-tcp-out=80,443,%GameFilterTCP% "))
        self.assertIn("%YoutubeWSProfile% --name=\"Domain TLS\"", self.args)
        self.assertNotIn("^", self.args)

    def test_lua_paths_use_forward_slashes_and_engine_library(self) -> None:
        argv = resolve(self.args)
        inits = [token for token in argv if token.startswith("--lua-init=")]
        self.assertEqual(
            inits,
            [
                "--lua-init=@C:/Users/A B/AppData/Roaming/2Wings/strategies/flowseal/2.0.0/lua/wssize-compensate.lua",
                "--lua-init=@C:/Users/A B/AppData/Roaming/2Wings/strategies/flowseal/2.0.0/lua/wssize-retry.lua",
                "--lua-init=@C:/Users/A B/AppData/Roaming/2Wings/strategies/flowseal/2.0.0/lua/blobs.lua",
                "--lua-init=@C:/Program Files/2Wings/lua/zapret-lib.lua",
                "--lua-init=@C:/Program Files/2Wings/lua/zapret-antidpi.lua",
            ],
        )
        self.assertEqual(prepare_argv(argv, lua_dir=LUA), argv)

    def test_quoted_values_with_spaces_stay_one_argument(self) -> None:
        argv = resolve(self.args)
        self.assertIn("--name=Domain TLS", argv)
        self.assertIn(r"--hostlist-exclude=C:\D\user_lists\list-exclude-user.txt", argv)
        self.assertIn("--filter-udp=12", argv)

    def test_youtube_ws_profile_comes_first_and_disabled_leaves_nothing(self) -> None:
        argv = resolve(self.args)
        first = argv.index("--name=GooglevideoWS")
        self.assertLess(first, argv.index("--name=Domain TLS"))
        self.assertIn("--lua-desync=multidisorder:pos=1,midsld-1:ip_id=zero", argv)
        self.assertIn("--ipcache-hostname=1", argv)

        disabled = resolve(self.args, "disabled")
        self.assertNotIn("--name=GooglevideoWS", disabled)
        self.assertFalse(any("wssize" in token for token in disabled))

    def test_ws_fake_adds_its_blob(self) -> None:
        self.assertIn("--blob=gz:0x00000000", resolve(self.args, "ws-fake"))


class PrepareTests(unittest.TestCase):
    def test_lua_library_is_added_when_missing(self) -> None:
        argv = ["--filter-tcp=443", "--lua-desync=multisplit:pos=1"]
        self.assertEqual(
            prepare_argv(argv, lua_dir=LUA),
            [f"--lua-init=@{LUA / name}" for name in ("zapret-lib.lua", "zapret-antidpi.lua")] + argv,
        )

    def test_winws1_options_are_rejected(self) -> None:
        with self.assertRaises(StrategyArgsError):
            prepare_argv(["--filter-tcp=443", "--dpi-desync=fake"], lua_dir=LUA)


class TemplateWatchTests(unittest.TestCase):
    def test_templates_are_untouched_and_watch_goes_after_import(self) -> None:
        argv = [
            "--wf-tcp-out=443",
            "--template=i",
            "--ipset-exclude=C:\\l\\ipset-exclude.txt",
            "--new",
            "--template=h",
            "--hostlist-exclude=C:\\l\\list-exclude.txt",
            "--import=i",
            "--new",
            "--filter-tcp=443",
            "--import=h",
            "--lua-desync=multisplit",
            "--new",
            "--filter-udp=12",
            "--import=i",
            "--lua-desync=fake",
        ]
        result = inject_tls_watch(argv, script=Path("w.lua"), writable_dir=Path("w"))
        watches = [i for i, token in enumerate(result) if token.startswith("--lua-desync=twowings_tls_watch")]
        self.assertEqual(len(watches), 2)
        self.assertEqual(result[watches[0]], "--lua-desync=twowings_tls_watch")
        self.assertEqual(result[watches[0] - 3], "--import=h")
        self.assertEqual(result[watches[1]], "--lua-desync=twowings_tls_watch:exclude=ip")
        self.assertEqual(result[watches[1] - 3], "--import=i")


if __name__ == "__main__":
    unittest.main()
