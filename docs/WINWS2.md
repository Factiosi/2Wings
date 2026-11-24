# Движок winws2 и стратегии

Читать при правке `src/modules/strategies`, `src/kernel`, `assets/lua`, `src/modules/tls_exclude`, `src/modules/updates/engine.py`, своей стратегии и при ошибках запуска winws2. Порядок работы — скил `twowings-winws2`.

## Поток запуска

```
GUI → daemon IPC → strategies.launcher.build_winws_launch(strategy)
                → .txt (аргументы winws1) → плейсхолдеры → strategies.winws2.to_winws2_argv → WinwsLaunchSpec
                → kernel.public.start(spec) → winws_runner → bin/winws2.exe (CREATE_NO_WINDOW)
```

Kernel не парсит стратегии: он принимает только готовый `WinwsLaunchSpec`. stdout winws2 уходит в DEVNULL, stderr читается только при немедленном выходе.

## Конвертер winws1 → winws2

Движок — `winws2.exe` из официального релиза zapret2 (`bol-van/zapret2`). Flowseal выпускает стратегии под winws1, поэтому в `%APPDATA%` хранятся аргументы winws1, а перевод в winws2 делается при каждом запуске в `modules/strategies/winws2.py`. Новый конвертер не требует перекачивать Flowseal.

- Перевод сохраняет семантику nfqws1, а не стиль PR Flowseal#18202: каждый фейк — отдельный `fake`-инстанс в группе своего `--payload` (tls/http/quic/discord/stun…), неявные умолчания nfqws1 прописаны явно (`fake_default_tls` с `rnd,rndsni,dupsid`, нулевые фейки 64/256 байт), `--dpi-desync-any-protocol` → группа «всё, что nfqws1 считал unknown» (`--payload=all` + Lua-фильтр `~…,empty`), `--dpi-desync-cutoff=nN` → `--out-range=<nN`, `multidisorder` → `multidisorder_legacy`.
- Fooling (`tcp_ts`, `tcp_seq`/`tcp_ack`/`tcp_ts_up` для badseq, `tcp_md5`) и `repeats` идут только в инстансы, шлющие фейки: в winws2 fooling у `multisplit`/`multidisorder` портил бы настоящие сегменты.
- Фейки подключаются через `--blob=fs_<имя файла>:@<путь>`, `blobs.lua` не нужен.
- Опция без точного аналога в winws2 → `ConversionError`, стратегия не запускается. Молча, с предупреждением в лог, теряется только `altorder` у `hostfakesplit`/`fakedsplit`: в winws2 его нет.
- «Своя стратегия»: аргументы winws1 конвертируются, аргументы winws2 (`--lua-desync`, `--payload`…) передаются как есть, библиотека Lua подключается автоматически. Подстановки те же, что у Flowseal (`%LISTS%list-general-user.txt`, `%BIN%`, `%GameFilterTCP%`), абсолютные пути остаются как есть.

## Установка движка

Движок обязателен и не зависит от стратегий. Если файлов winws2 нет, daemon скачивает официальный релиз zapret2 со сверкой `sha256sum.txt` — независимо от `strategy_source` и настроек автообновления. При `auto_promote_updates` и остановленном winws2 он обновляет движок на старте.

Из архива Flowseal берутся только стратегии, листы, фейки `.bin` и `utils`. Его `winws.exe` и `WinDivert.dll` не ставятся: у zapret2 свой пропатченный DLL. Оставшийся от старых версий `bin/winws.exe` считается своим: его гасит остановка и удаляет установка движка.

## Служба WinDivert

`migrate_legacy_service` при старте daemon гасит оставшийся движок и удаляет службу. Пока движок держит драйвер, удалять службу нельзя: она получает `DeleteFlag=1` и `Start=4`, и следующий запуск падает с кодом 1058. Поэтому:

- `kill_winws` ждёт выхода движка;
- `cleanup_windivert_services` ждёт удаления службы;
- `WinwsRunner.start` повторяет запуск при занятом драйвере.

Движок переживает обновление программы: установщик гасит только саму программу. `kernel/service_api.py` — старый Win32 SCM API, он нужен только `migrate.py` для удаления прежней службы `zapret`; для обычного запуска не используется.

## Автоисключение по ошибке TLS

Настройка `tls_auto_exclude`, по умолчанию включена. Сервер может ответить на изменённый обходом ClientHello открытым фатальным TLS alert (`15 03 xx 00 02 02`) или простым `HTTP/1.x 400` (так делает Tengine у aliexpress.ru: фейк доходит до сервера, и тот читает мусор как HTTP). В браузере это ERR_SSL_PROTOCOL_ERROR. Тогда домен уходит в `list-exclude-user.txt`, а для профилей без `--hostlist-exclude` (игровой фильтр, ipset) — адрес в `ipset-exclude-user.txt`.

- `inject_tls_watch` (`strategies/winws2.py`): `--wf-raw-part` перехватывает только такие входящие пакеты; `twowings_tls_watch` (`assets/lua/twowings-tls-watch.lua`) стоит первым в каждом профиле с `--in-range=a`/`--out-range=x`, затем диапазоны сбрасываются. Отчёт — строка в `tls-alerts.txt` в каталоге `--writable` (`%APPDATA%\2Wings\cache\winws2`).
- `modules/tls_exclude/watcher.py` в daemon раз в 2 с забирает файл (rename) и дописывает листы под пометкой `# 2Wings: …`; winws2 перечитывает листы сам.
- По RST, ретрансмиссиям и молчанию не исключаем: так выглядит и блокировка DPI. Зашифрованный alert (обычное закрытие TLS 1.2) фильтр не пропускает.
- В тестировании стратегий детектор выключен (`tls_watch=False`): тестируемая стратегия не должна править листы.

## Исключения программ по `.exe` нет — осознанно

Пробовали монитор WinDivert SOCKET (PID → локальный порт) и Lua-фильтр первым в профиле winws2. На сетевом уровне WinDivert PID недоступен, события SOCKET/FLOW приходят асинхронно, а `connect()` драйвер не придерживает (без sniff сразу `FWP_ACTION_BLOCK`). Итог — гонка: первые пакеты (QUIC Initial, часть ClientHello) успевают в обработку. Без гонки и без задержки это делает только свой подписанный WFP-драйвер. Не возвращаться без нового механизма.
