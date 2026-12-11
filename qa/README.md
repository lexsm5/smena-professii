# QA-пакет «Смена профессии»
Исполнитель: Алексей Тренделев. Проверенная копия: `53f8d19d18ddcd5516154bb4c84ea309a1309593` (идентификатор из ZIP), 10.12.2026. Приложение не изменено. Распакуйте архив в корень репозитория, где уже есть `main.py`, `index.html`, `ansible/`, `docs/analysis/reference-skill-sets.json`. Все новые файлы находятся в `qa/`.

## Запуск
```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r qa/requirements-test.txt
python -m pytest qa/tests -v --junitxml=qa/evidence/backend-local.xml
python -m playwright install chromium firefox webkit
python -m pytest qa/ui -v --junitxml=qa/evidence/ui-local.xml
QA_BROWSER=firefox python -m pytest qa/ui -v
QA_BROWSER=webkit python -m pytest qa/ui -v
QA_BROWSER_CHANNEL=chrome python -m pytest qa/ui -v
QA_BROWSER_CHANNEL=msedge python -m pytest qa/ui -v
```
Chrome/Edge должны быть установлены для соответствующего channel. WebKit — приближение, не нативный Safari; Safari на macOS/iOS проверить вручную. В PowerShell вместо префикса `QA_BROWSER=firefox` используйте `$env:QA_BROWSER='firefox'` и отдельную команду pytest; перед сменой канала очистите переменные. UI-тесты запускают временную копию приложения с отдельной SQLite и свободным локальным портом (HOST/PORT). Не используют настоящий аккаунт hh.ru/SuperJob. Ответ вакансий подменён в UI-сценарии, HTTP-транспорт подменён в серверных тестах. Браузерная матрица и ручные шаги: `test-plan.md`.

## Ansible
```bash
python -m pip install ansible
cd ansible
ansible-galaxy install -r requirements.yml -p roles
cd ..
bash qa/check_playbooks.sh
```
Скрипт перебирает все `.yml` и `.yaml` непосредственно в `ansible/playbooks/`, запускается из любого рабочего каталога, использует `ansible/ansible.cfg`, продолжает проверку после ошибки и возвращает 1 при любой ошибке; 127 при отсутствии Ansible, 2 при отсутствии файлов. Ничего не развёртывает. В среде проверки `ansible-playbook` отсутствовал: реальный синтаксис не проверен. `bash -n` и имитация одного сбоя проверены.

## Миграция React/PostgreSQL
В приложенном архиве нет React, PostgreSQL, схемы/миграций и новой сборки. Тесты `qa/migration/test_deployed.py` рассчитаны на сохранение HTTP-контракта. Только на изолированном тестовом стенде (создают записи истории, очистить тестовую БД после прогона):
```bash
python -m pip install 'psycopg[binary]'
export QA_MIGRATED_URL=http://127.0.0.1:8000
export QA_ALLOW_TEST_WRITES=1
export QA_PG_DSN='postgresql://...'  # не коммитить пароль
export QA_PG_CATALOG_SQL=/absolute/path/catalog-query.sql
python -m pytest qa/migration -v
```
SQL должен быть согласован со схемой новой БД и возвращать одну строку с одним JSON-значением в форме ответа `/api/catalog`: `groups` (id/title/skills с id/name) и `professions_total`. Запрос выполняется в транзакции READ ONLY. Сопоставление БД/API проверяет эквивалентность данных, но само по себе не доказывает чтение из БД: дополнительно провести эксперимент PG-02 из тест-плана. Не придумывать таблицы до получения схемы. Селекторы UI после миграции адаптировать к React по фактической разметке. Моки отказов вакансий перенести в новый backend или использовать согласованный тестовый proxy, не атаковать реальные API.

## Результаты текущей копии
51 backend-тест прошёл. 15 UI-сценариев остановились на блокировке Chromium `ERR_BLOCKED_BY_ADMINISTRATOR` (5 failed, 10 errors в pytest, все 15 классифицируются Blocked, а не дефекты приложения). 12 migration-тестов пропущены: нет стенда. Логи и JUnit XML в `evidence/`. Пилот и нативные браузеры не выполнены. `defects.md` содержит наблюдения по коду, а не фиктивный динамический прогон. Не изменять статусы на PASS без новых подтверждений. В матрице этой копии эталоны относятся к FR-003/NFR-002 (TC-02), FR-009 — Ansible (TC-06); в задании на скриншоте FR-009 также указан для сравнения, поэтому ссылка на эталоны приведена отдельно, без перенумерации требований.
