# Публикация GitHub — только после подтверждения владельца

Ни репозиторий, ни заявка OpenAI не публикуются автоматически. Сначала владелец проверяет архив `VibeCod-AgentKit-v0.2.2-PUBLIC.zip` и даёт разрешение.

1. **Проверить права и бренд:** принять Apache-2.0, проверить `NOTICE` и `LICENSE`, убедиться, что владелец согласен с названием `VibeCod AgentKit`.
2. **Проверить чистоту архива:** нет `.env`, `data/`, баз, кешей, логов, ключей, токенов, коммерческого кода и клиентских данных. В архиве только исходники, тесты, публичные отчёты сканеров и скриншоты без секретов.
3. **Проверить установку:** чистое окружение Python 3.11, 3.12, 3.13; `python -m pip install --require-hashes -r requirements.lock`; `python -m pip install --no-deps .`; `python -m unittest discover -s tests -v` (20 тестов); браузерный smoke `python tests/browser_smoke.py --out screenshots`; сканеры pip-audit, gitleaks, ruff, bandit.
4. **Проверить Docker:** `docker compose up --build`, открыть http://127.0.0.1:8000, проверить `/health`, uid 10001 и `python -m agentkit backup` / `restore` внутри контейнера. В локальной среде без Docker это делает CI job `docker` после push; до публикации нужно увидеть зелёный CI.
5. **Создать репозиторий** `vibecod-agentkit` на своём аккаунте (сначала обязательно private; открыть доступ только после зелёного CI и разрешения владельца).
6. **Первый push:** в распакованном каталоге `VibeCod-AgentKit` выполнить:
   ```sh
   git init
   git add .
   git status
   git diff --cached --stat
   git commit -m "Initial public release: VibeCod AgentKit v0.2.2"
   git branch -M main
   git remote add origin <URL репозитория>
   git push -u origin main
   ```
   Токены и пароли в URL не вставлять; использовать настроенный git credential helper или SSH-ключ.
7. **Проверить CI:** все jobs (`test` matrix, `security`, `browser`, `docker`) должны быть зелёными; scanner reports доступны как artifacts.
8. **Оформить репозиторий:** вставить описание и Topics из `docs/GITHUB_METADATA.md`; включить private vulnerability reporting; создать тег `v0.2.2` и GitHub Release с заметками из `CHANGELOG.md` / `docs/GITHUB_METADATA.md`.
9. **Заявка OpenAI:** заполнить `docs/OPENAI_APPLICATION.md` реальными ссылками и фактами после публикации; не указывать несуществующую статистику и не отправлять без подтверждения владельца.
10. **Приватность:** не выкладывать `.env`, `data/`, `*.db`, архивы, локальные логи и персональные данные. В отчётах сканеров не должно быть локальных путей и данных пользователей.
