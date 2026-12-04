# Движок winws2 и стратегии

Читать при правке `src/modules/strategies`, `src/kernel`, `assets/lua`, `src/modules/tls_exclude`, `src/modules/updates/engine.py`, своей стратегии и при ошибках запуска winws2. Порядок работы — скил `twowings-winws2`.

## Поток запуска

```
GUI → daemon IPC → strategies.launcher.build_winws_launch(strategy)
                → .txt (аргументы winws2 из .bat Flowseal) → подстановки → strategies.winws2.prepare_argv → WinwsLaunchSpec
                → kernel.public.start(spec) → winws_runner → bin/winws2.exe (CREATE_NO_WINDOW, cwd — папка фейков)
```

Kernel не парсит стратегии: он принимает только готовый `WinwsLaunchSpec`. stdout winws2 уходит в DEVNULL, stderr читается только при немедленном выходе.

## Стратегии Flowseal

С версии 2.0.0 Flowseal выпускает стратегии под winws2; более старые версии 2Wings не поддерживает. Старый Flowseal (ниже `MIN_FLOWSEAL_VERSION`) и движок (ниже `MIN_ENGINE_VERSION`, нужен для `--ipcache-hostname` и wssize) обновляются на старте независимо от `auto_promote_updates`.

- `parser.parse_bat_file` берёт аргументы после `winws2.exe` и сохраняет подстановки: `%BIN%`, `%LISTS%`, `%LUA%`, `%GameFilterTCP%`, `%GameFilterUDP%`, `%YoutubeWSOptions%`, `%YoutubeWSProfile%`. `resolve_strategy_args` заменяет их при запуске.
- `%LUA%` — Lua Flowseal версии (`flowseal\{version}\lua`: `blobs.lua`, `wssize-*.lua`, `quic-upgrade.lua`), кроме `zapret-lib.lua` и `zapret-antidpi.lua`: их берём от движка (`{program_root}/lua`). Пути в `--lua-init` — с прямыми слешами.
- `blobs.lua` ищет `.bin` в текущей папке, поэтому winws2 запускается с `cwd` = папка фейков.
- YouTube WS — настройка `youtube_ws` (главная, «Настройки фильтров»), режимы как в `service.bat` Flowseal (`modules/strategies/youtube_ws.py`), по умолчанию `ws-disorder`.
- `tokenize_winws_args` делит строку как командная строка Windows: значения в кавычках с пробелами (`--name="Domain TLS"`, `C:\Program Files`) остаются одним аргументом, кавычки снимаются.
- `prepare_argv` дописывает библиотеку Lua, если её нет, и отвергает опции winws1 (`--dpi-desync…`) — `StrategyArgsError`.
- «Своя стратегия» — аргументы winws2 с теми же подстановками; абсолютные пути остаются как есть.

## Установка движка

Движок обязателен и не зависит от стратегий. Если файлов winws2 нет, daemon скачивает официальный релиз zapret2 со сверкой `sha256sum.txt` — независимо от `strategy_source` и настроек автообновления. При `auto_promote_updates` и остановленном winws2 он обновляет движок на старте.

Из архива Flowseal берутся только стратегии, листы, фейки `.bin`, Lua (без библиотеки zapret2) и `utils`. Его `winws2.exe` и `WinDivert.dll` не ставятся. Оставшийся от старых версий `bin/winws.exe` считается своим: его гасит остановка и удаляет установка движка.

## Служба WinDivert

`migrate_legacy_service` при старте daemon гасит оставшийся движок и удаляет службу. Пока движок держит драйвер, удалять службу нельзя: она получает `DeleteFlag=1` и `Start=4`, и следующий запуск падает с кодом 1058. Поэтому:

- `kill_winws` ждёт выхода движка;
- `cleanup_windivert_services` ждёт удаления службы;
- `WinwsRunner.start` повторяет запуск при занятом драйвере.

Движок переживает обновление программы: установщик гасит только саму программу. `kernel/service_api.py` — старый Win32 SCM API, он нужен только `migrate.py` для удаления прежней службы `zapret`; для обычного запуска не используется.

## Автоисключение по ошибке TLS

Настройка `tls_auto_exclude`, по умолчанию включена. Сервер может ответить на изменённый обходом ClientHello открытым фатальным TLS alert (`15 03 xx 00 02 02`) или простым `HTTP/1.x 400` (так делает Tengine у aliexpress.ru: фейк доходит до сервера, и тот читает мусор как HTTP). В браузере это ERR_SSL_PROTOCOL_ERROR. Тогда домен уходит в `list-exclude-user.txt`, а для профилей без `--hostlist-exclude` (игровой фильтр, ipset) — адрес в `ipset-exclude-user.txt`.

- `inject_tls_watch` (`strategies/winws2.py`): `--wf-raw-part` перехватывает только такие входящие пакеты; `twowings_tls_watch` (`assets/lua/twowings-tls-watch.lua`) стоит первым в каждом рабочем профиле (после последнего `--import`: он затирает настройки профиля) с `--in-range=a`/`--out-range=x`, затем диапазоны сбрасываются. Шаблоны (`--template`) не трогаются; `--hostlist-exclude` из импортированного шаблона считается своим. Отчёт — строка в `tls-alerts.txt` в каталоге `--writable` (`%APPDATA%\2Wings\cache\winws2`).
- `modules/tls_exclude/watcher.py` в daemon раз в 2 с забирает файл (rename) и дописывает листы под пометкой `# 2Wings: …`; winws2 перечитывает листы сам.
- По RST, ретрансмиссиям и молчанию не исключаем: так выглядит и блокировка DPI. Зашифрованный alert (обычное закрытие TLS 1.2) фильтр не пропускает.
- В тестировании стратегий детектор выключен (`tls_watch=False`): тестируемая стратегия не должна править листы.

## Исключения программ по `.exe` нет — осознанно

Пробовали монитор WinDivert SOCKET (PID → локальный порт) и Lua-фильтр первым в профиле winws2. На сетевом уровне WinDivert PID недоступен, события SOCKET/FLOW приходят асинхронно, а `connect()` драйвер не придерживает (без sniff сразу `FWP_ACTION_BLOCK`). Итог — гонка: первые пакеты (QUIC Initial, часть ClientHello) успевают в обработку. Без гонки и без задержки это делает только свой подписанный WFP-драйвер. Не возвращаться без нового механизма.
