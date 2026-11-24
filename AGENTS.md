# AGENTS.md — 2Wings

**2Wings** (в коде `twowings`, до версии 1.5.8 — Tigo) — программа для Windows на PySide6 и QFluentWidgets. Она управляет обходом блокировок на движке winws2 (zapret2): пользователь выбирает стратегию Flowseal, запускает и останавливает обход без консольных окон, тестирует стратегии, правит листы, hosts и DNS, программа обновляется с GitHub.

Здесь — только то, что нужно в любой задаче. Подробности подсистем — в справочниках ниже: читай нужный, когда задача попадает под его условие.

## Точки входа

Один исполняемый файл, три режима (`run.py`). Первым делом каждый режим вызывает `paths.migrate_legacy_app_data()` и `verify_frozen_layout()`.

```
run.py --daemon                      # фоновый процесс, трей
  → ensure_admin() (UAC), мьютекс одного экземпляра
  → daemon.main.run_daemon(): IPC-сервер, трей, затем в фоне
      ensure_layout, bootstrap_user_lists, load_cache, initialize_runtime,
      start_monitor, run_startup_updates, проверки hosts и DNS,
      ensure_runtime_installed (движок), запуск последней стратегии

run.py                               # окно
  → ensure_admin() (UAC)
  → require_daemon_for_gui()         # без daemon окно не стартует
  → register_gui_with_daemon(pid), load_cache()
  → ui.app.main(): QApplication → install_dispatcher → apply_theme → MainWindow

run.py --debug-console               # консоль отладки, читает debug.log
TwoWingsUpdate.exe                   # окно обновления, Win32 без Qt (src/update_splash)
```

## Границы

| Кто | Что делает | Чего не делает |
|-----|------------|----------------|
| daemon (`src/daemon`) | winws2, трей, IPC, обновления, плановые проверки hosts, тесты стратегий | не рисует окно |
| окно (`src/ui`) | страницы, уведомления; всё управление обходом — через IPC | не запускает и не гасит winws2, даже в тестах |
| `src/kernel` | `WinwsLaunchSpec` → запуск, остановка, монитор PID | не знает о стратегиях, UI и тестах |
| `src/modules/*` | способности: стратегии, тесты, обновления, hosts, DNS, листы, TG WS Proxy… | не импортируют `ui` (кроме цветов журнала тестов из `src.ui.theme`) |
| `src/core` | пути, настройки, права, журнал (`debug_log`), события | — |

Запрос к daemon из окна — только вне потока окна (`dispatch.run_bg`): сокет может подвиснуть на секунды. MCP-автоматизация работает с daemon из исходников; собранному daemon нужен `TWOWINGS_AUTOMATION=1` (`docs/AUTOMATION.md`).

## Пути данных

Все пути — только через `src/core/paths.py`.

| Что | Где |
|-----|-----|
| winws2, WinDivert, cygwin | `{program_root}/bin`, версия zapret2 — `{program_root}/engine-version.txt` |
| Lua zapret2 | `{program_root}/lua` |
| utils Flowseal | `{program_root}/utils` |
| стратегии и листы Flowseal | `%APPDATA%\2Wings\strategies\flowseal\{version}\` (`*.txt`, `lists\`) |
| листы пользователя | `%APPDATA%\2Wings\strategies\flowseal\user_lists\` |
| фейки | `%APPDATA%\2Wings\strategies\flowseal\bin\` |
| настройки | `%APPDATA%\2Wings\settings.json` |
| кэш (результаты тестов, каталог hosts, серверы YouTube, `winws2\`) | `%APPDATA%\2Wings\cache\` |
| журнал | `%APPDATA%\2Wings\debug.log` (записи живут час) |
| обновлятор | `%LOCALAPPDATA%\2Wings\updater\<ревизия>` |

## Обязательные правила

Нарушение любого из них уже стоило данных пользователя или релиза.

**Данные пользователя**

- Окно вживую — только с `APPDATA`, указывающим на временную папку. Иначе появится настоящий `%APPDATA%\2Wings\settings.json`, и перенос данных с Tigo больше не сработает.
- В hosts — только свои блоки `# >>> twowings:<id> >>>`; чужие строки не трогать. Копия `hosts.twowings.bak` — перед первой записью. Любой адрес перед записью проверяется подключением к 443.
- Hosts-сервисы — один DNS-профиль на все, без подмены другим профилем. Zapret DNS не возвращать. SQLite каталога — только через `closing(...)`.
- Служба WinDivert удаляется только после выхода движка и с ожиданием удаления: иначе следующий запуск падает с кодом 1058.
- Движок — только из официального релиза zapret2 со сверкой `sha256sum.txt`. `winws.exe` и `WinDivert.dll` из Flowseal не ставить.
- Конвертер winws1 → winws2: опция без точного аналога — `ConversionError`, а не молчаливая потеря.
- Тестируемая стратегия не правит листы: в тестах `tls_watch=False`.

**Релизы**

- В каждом релизе — `2Wings-Setup-X.Y.Z.exe` и `Tigo-Setup-X.Y.Z.exe`, оба с `.sha256`. Самообновление 2Wings ищет первое имя, обновлятор 1.5.8 — второе.
- `AppId` установщика не менять: установка заменяет Tigo на месте.
- Изменил `src/update_splash` — подними `UPDATER_REVISION` и пересобери `scripts/build_update_splash.ps1`.
- Номер версии — в `src/core/version.py` и `tools/twowings_installer.iss`, без приставок; `-dev` срезает сборка. Большой шаг (2.1.0) назначает только пользователь.
- Пуш, тег и релиз — только по прямой просьбе пользователя. Порядок выпуска — скил `twowings-release`.
- Все тексты 2Wings только на русском: интерфейс, коммиты, заметки релизов, описание репозитория.

## Не трогать без запроса

- DNS — `src/modules/dns/`, страница `ui/pages/dns.py`. Список DNS на странице (Comss, Cloudflare, Google, Quad9) не расширять.
- Режим «Своя стратегия» (`settings.strategy_source == "custom"`): скрывает тестирование стратегий и редактирование листов.
- «Настройки для продвинутых пользователей» (`settings.advanced_mode`): без них нет «Изменения DNS», «Редактирования hosts» и выбора источника стратегий. У новой установки выключены; `settings.json` без этого ключа — от прежней версии — читается как включённые.
- Исключение программ по `.exe`: пробовали, гонка с WinDivert неустранима без своего WFP-драйвера ([docs/WINWS2.md](docs/WINWS2.md)).
- Переименование 2Wings и папки репозитория.

## Скилы

Лежат в `.claude/skills/`. Скил — порядок действий; справочник — устройство.

| Скил | Когда |
|------|-------|
| `twowings-log` | коммит, ветка, номер версии, тег, текст заметки |
| `twowings-release` | выпуск (`/twowings-release X.Y.Z`), сборка установщика |
| `twowings-structure` | новая папка, модуль, страница, тест, скрипт, документ, ассет |
| `twowings-ui` | правка `src/ui` |
| `twowings-winws2` | движок, конвертер, Lua, автоисключение TLS, ошибки запуска |
| `twowings-hosts` | hosts, DNS, «сервис не открывается» |
| `twowings-test` | прогон тестов, смысл ячеек теста стратегий |

## Справочники

| Файл | Читать, когда |
|------|---------------|
| [docs/WINWS2.md](docs/WINWS2.md) | правишь стратегии, kernel, Lua, `tls_exclude`, установку движка, службу WinDivert |
| [docs/HOSTS.md](docs/HOSTS.md) | правишь hosts, DNS, каталог сервисов, «Серверы YouTube» |
| [docs/UI.md](docs/UI.md) | правишь окно, отрисовку, анимации, трей, окно обновления; проверяешь окно вживую |
| [docs/STRATEGY_TESTING.md](docs/STRATEGY_TESTING.md) | правишь тестирование стратегий или разбираешь его результат |
| [docs/TIGO.md](docs/TIGO.md) | правишь перенос данных, автозапуск, установщик, обновлятор, перед выпуском |
| [docs/BUILD.md](docs/BUILD.md) | собираешь, ставишь зависимости, выпускаешь |
| [docs/AUTOMATION.md](docs/AUTOMATION.md) | управляешь daemon через MCP |

`docs/HANDOFF.md` — локальная записка о текущем состоянии работы, в git не входит; если есть, прочитай в начале сессии.

## Работа агента

- Тесты — `.venv\Scripts\python -m unittest discover -s tests`. Системный Python без зависимостей не годится.
- Запуск `winws2.exe` из оболочки агента среда блокирует: давай пользователю готовую команду.
- Длинные скрипты правок пиши файлом в scratchpad: в Bash-heredoc кавычки ломают разбор. Упавший на середине скрипт уже применил первую половину — проверь `git diff` перед повтором.
- В PowerShell путь в кавычках без `&` просто печатается, а не запускается.
