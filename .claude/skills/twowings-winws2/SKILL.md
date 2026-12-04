---
name: twowings-winws2
description: >-
  Движок winws2 (zapret2), разбор стратегий Flowseal 2.0.0+, Lua, YouTube WS,
  автоисключение по ошибке TLS, установка движка. Применять при правке
  src/modules/strategies, src/kernel, assets/lua, modules/tls_exclude,
  modules/updates/engine.py, своей стратегии и при ошибках запуска winws2.
---

# winws2 в 2Wings

Сначала прочитай `docs/WINWS2.md`.

## Опоры

- Разбор .bat — `parser.py` (`parse_bat_file`, `resolve_strategy_args`), подготовка — `winws2.py` (`prepare_argv`, `StrategyArgsError`, `inject_tls_watch`), YouTube WS — `youtube_ws.py`, сборка запуска — `launcher.py` (`build_winws_launch`, `resolve_custom_args`). Поддерживаются только стратегии winws2 (Flowseal 2.0.0+); при новой версии Flowseal сверяй `service.bat` (подстановки, YouTube WS) и `lua/`.
- Справка по ключам — исходники и документация релиза `bol-van/zapret2`; Lua-функции — `{program_root}/lua/zapret-*.lua`.
- winws2 срезает `\` в тексте `--lua-init`: пути туда — с прямыми слешами. Хостлисты и ipset winws2 перечитывает сам при изменении файла.
- Движок ставится из релиза zapret2 со сверкой `digest` ассета GitHub и `sha256sum.txt` по файлам архива. Из Flowseal берутся только стратегии, листы, фейки, Lua (без `zapret-lib`/`zapret-antidpi`) и `utils`.
- В тестировании стратегий `tls_watch=False`: тест не должен править листы.
- Исключение программ по `.exe` не возвращать (`docs/WINWS2.md`).

## Проверка

- `tests/test_winws2.py`, `test_engine.py`, `test_tls_exclude.py`, `test_custom_args.py`.
- Разбор аргументов вживую — `bin\winws2.exe --dry-run <аргументы>` (ждём «command line parameters verified»). Запуск winws2 из оболочки агента среда блокирует: дать пользователю готовую команду или скрипт и попросить вывод.
- Перед запуском движка — `_engine_preflight()`; каких файлов нет — `paths.missing_engine_files()`.
