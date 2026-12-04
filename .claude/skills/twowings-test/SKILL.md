---
name: twowings-test
description: >-
  Прогон тестов 2Wings и смысл проверок тестирования стратегий (HTTP, TLS1.2,
  TLS1.3, UNSUP, пинг, вердикт «Полностью работает»). Применять перед
  коммитом, после правки кода и при вопросах о результатах теста стратегий.
---

# Тесты 2Wings

## Прогон

- Все: `.venv\Scripts\python -m unittest discover -s tests` — так же их гоняет `deploy_release.ps1`. Системный Python без пакета `mcp` падает на `tests/test_mcp_server.py`; это не регрессия, бери `.venv`.
- Страницы и виджеты в тестах — с `QT_QPA_PLATFORM=offscreen`. Запускать окно вживую только с `APPDATA`, указывающим на временную папку: иначе пустая папка данных появится раньше настоящего переноса.
- Одна тема: `.venv\Scripts\python -m unittest tests.test_winws2 -v`.
- Новое поведение — новый тест в `tests/test_<тема>.py` рядом с соседями; сеть и процессы — через `unittest.mock.patch`, не вживую.
- Smoke daemon — `scripts/smoke_ipc_ping.py`; MCP-автоматизация — `docs/AUTOMATION.md`.

## Тестирование стратегий

Устройство — `docs/STRATEGY_TESTING.md`.


- Проба — `src/modules/strategy_testing/probe.py`: на каждый адрес `curl.exe` с `--http1.1`, `--tlsv1.2`, `--tlsv1.3`, плюс пинг DNS-серверов.
- Вердикт — `score_results` в `probe.py` и `_score_to_status` в `runner.py`: все засчитанные ячейки OK — «Полностью работает», от половины — «Частично».
- **TLS 1.3 показывается, но не засчитывается** (`UNSCORED_LABELS`). Системный `curl.exe` работает через Schannel, а curl включает TLS 1.3 на Schannel только с Windows 11 / Server 2022 (сборка 20348+). На Windows 10 там всегда UNSUP, ключ реестра этого не меняет; браузеры используют свои TLS-библиотеки.
- При включённом YouTube WS проба адресов `googlevideo.com` повторяет неудачный запрос один раз: `wssize-retry.lua` Flowseal сбрасывает первое подключение к адресу, имени которого winws2 ещё не знает. Браузер сразу подключается заново, curl — нет, и без повтора первая ячейка (HTTP) даёт UNSUP (код 35).
- Код curl 35 сейчас тоже даёт UNSUP — так маскируется обрыв рукопожатия DPI. Чинить вместе с переходом проверки TLS 1.3 на Python, если пользователь попросит.
