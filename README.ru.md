# VibeCod AgentKit — открытое ядро

Самостоятельный локальный сервис для регистрации ИИ-агентов, хранения памяти, задач с версионностью, наблюдений за лимитами и журнала. REST API на FastAPI, SQLite, HTML/JS, локальная панель и MCP по stdio только для чтения. Версия 0.2.2.

[English README](README.md) · [API](docs/API.md) · [Безопасность](SECURITY.md) · [План](ROADMAP.md) · [Публикация](docs/PUBLISH_RU.md)

## Скриншоты

Панель на компьютере (раздел «Задачи»):

![Интерфейс на компьютере](screenshots/agentkit-desktop.png)

Мобильный вид 390×844:

<img src="screenshots/agentkit-mobile.png" width="320" alt="Мобильный интерфейс">

## Запуск

1. Установите Python 3.11+ (проверено на 3.11, 3.12 и 3.13).
2. Создайте чистое окружение: `python -m venv .venv`, активируйте его (`source .venv/bin/activate`, в PowerShell `.venv\Scripts\Activate.ps1`).
3. Установите зависимости по полному lock-файлу с проверкой хешей: `python -m pip install --require-hashes -r requirements.lock`.
4. Установите сам пакет (появятся команды `agentkit` и `agentkit-mcp`, а `python -m agentkit.mcp_server` будет работать из любого каталога): `python -m pip install --no-deps .`.
5. Сгенерируйте секрет: `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Установите его в `AGENTKIT_TOKEN` через export (Linux/macOS) или `$env:AGENTKIT_TOKEN` (PowerShell).
6. Запустите `python -m agentkit`; откройте http://127.0.0.1:8000 и введите секрет.
7. Создайте агента, задачу, заметку и при необходимости снимок лимита. Данные сохраняются в `data/agentkit.db`.

Для Docker: скопируйте `.env.example` в `.env`, замените шаблон секрета и выполните `docker compose up --build`. Данные в именованном томе. Образ ставит зависимости из `requirements.lock` с проверкой хешей, работает под non-root uid 10001; CI job `docker` собирает образ, проверяет `/health`, uid и резервное копирование.

## MCP по stdio

После чистой установки из шагов 3–4 в окружении есть `agentkit-mcp` и модуль `agentkit.mcp_server`. Токен `AGENTKIT_TOKEN` для MCP не нужен: сервер читает файл SQLite напрямую с правами ОС.

Скопируйте `examples/mcp-config.json` в настройки доверенного MCP-клиента и замените оба placeholder-пути на абсолютные:

- `command` — абсолютный путь к Python из того же окружения: например `/home/user/agentkit/.venv/bin/python` или `C:\Users\user\agentkit\.venv\Scripts\python.exe`;
- `AGENTKIT_DB` — абсолютный путь к той же базе, что использует API (например `/home/user/agentkit/data/agentkit.db` или `C:\Users\user\agentkit\data\agentkit.db`).

Вместо Python можно указать установленную команду `agentkit-mcp` (`.../.venv/bin/agentkit-mcp` или `...\.venv\Scripts\agentkit-mcp.exe`) с пустым списком `args`. Доступны только чтение агентов, задач, памяти указанного агента, лимитов и журнала; записи и запуска моделей нет. MCP наследует права файловой системы — подключайте только доверенных клиентов.

## Возможности и ограничения
- Регистрация и заявленный статус агента, а не автоматическое обнаружение процессов.
- Задачи с прогрессом, статусом, ответственным и optimistic locking: устаревшая версия получает HTTP 409.
- Память — локальные текстовые записи с поиском, сроком хранения, удалением и флагом `untrusted`; содержимое заметок не является системными инструкциями.
- Лимиты — снимки фактических или вручную введённых измерений с указанием источника, времени и окна. Нет интеграции с кабинетами провайдеров. Нет снимка — лимит неизвестен.
- MCP: пять методов чтения через официальный Python SDK. Только локальный доверенный клиент, без запуска моделей или записи.
- Журнал фиксирует факт изменения и ID, без текста памяти и ключей. Это не неизменяемый журнал и не многопользовательский аудит.
- Доступ: мастер-токен оператора и отзываемые токены `operator`/`readonly`/`agent`; агентский токен видит только свои данные. Локальная установка, не выставлять в интернет без TLS/rate limiting (P2).

## Проверка
`python -m unittest discover -s tests -v` — 20 тестов.

Браузерная проверка (нужны Playwright и Chromium): `python tests/browser_smoke.py --out screenshots`. Отчёты pip-audit, gitleaks, ruff и bandit лежат в `reports/` (см. `reports/README.md`), скриншоты — в `screenshots/`.

Подробности API: `docs/API.md`; безопасность: `SECURITY.md`; публикация: `docs/PUBLISH_RU.md`; метаданные GitHub: `docs/GITHUB_METADATA.md`; черновик заявки: `docs/OPENAI_APPLICATION.md`.

Ни один реальный агент или боевой сервер не затронут. Все проверки проводят работу с временными локальными БД.

Релиз 0.2.2 прошёл все 12 заданий [GitHub Actions](https://github.com/travelkz394-glitch/vibecod-agentkit/actions/runs/53084097413): девять сочетаний ОС/Python, безопасность, браузер и Docker Compose с backup/restore. Старые отчёты и скриншоты относятся к 0.2.1. Подробности и проверенный коммит: [отчёт](docs/RELEASE_VERIFICATION.md).
