# Зрізи Mini Issue Tracker

Шляхи до файлів наведено від кореня репозиторію. Команда готує каркас, ініціалізацію SQLite та спільну тестову фікстуру до зрізів.

## A. Створення й читання

- Зміни: `app/schemas.py`, `app/database.py`, `app/services.py`, `app/routes.py`, `tests/test_issues.py`.
- Читати: [операції POST і GET /issues](../../../../docs/api-contract.md#операції), [контракт полів](../../../../docs/requirements.md#контракт-полів).
- Критерії: US-01 AC-01-01–03, US-02 AC-02-01–02 для перегляду та відсутнього id, US-07 AC-07-01 для збереження заявки.
- Сценарії: T01, T02, T03, T13.

## B. Зміни й стани

- Зміни: `app/schemas.py`, `app/database.py`, `app/services.py`, `app/routes.py`, `tests/test_issues.py`.
- Читати: [часткове оновлення](../../../../docs/requirements.md#часткове-оновлення), [життєвий цикл](../../../../docs/requirements.md#життєвий-цикл), [помилки API](../../../../docs/api-contract.md#результати-та-помилки).
- Критерії: US-03 AC-03-01–03, US-04 AC-04-01–03, US-05 AC-05-01–02, US-07 AC-07-02.
- Сценарії: T07, T08, T09, T10, T14.

## C. Коментарі

- Зміни: `app/schemas.py`, `app/database.py`, `app/services.py`, `app/routes.py`, `tests/test_comments.py`.
- Читати: [операції з коментарями](../../../../docs/api-contract.md#операції), [контракт полів](../../../../docs/requirements.md#контракт-полів), [життєвий цикл](../../../../docs/requirements.md#життєвий-цикл).
- Критерії: US-06 AC-06-01–03, US-07 AC-07-01 для збереження коментаря.
- Сценарії: T11, T12, а для T13 — наскрізне збереження заявки, виконавця, статусу та коментаря у спільному тесті за AC-07-01.

## D. Фільтри

- Зміни: `app/schemas.py`, `app/services.py`, `app/routes.py`, `tests/test_issues.py`.
- Читати: [GET /issues](../../../../docs/api-contract.md#операції), [результати й помилки](../../../../docs/api-contract.md#результати-та-помилки).
- Критерії: US-02 AC-02-01–02 для фільтрів та порожнього списку.
- Сценарії: T04, T05, T06.

## E. Рекомендація FR-08

- Зміни: app/triage.py, app/triage_rules.py, app/triage_provider.py, app/routes.py, app/main.py, data/category_cards.json, tests/test_triage.py.
- Читати: [US-08 і AC-08-01–05](../../../../docs/requirements.md#us-08-рекомендація-ai-fr-08), [контракт POST /issues/{id}/triage](../../../../docs/api-contract.md#рекомендація-fr-08).
- Базовий шлях має до одного виклику. Агент підтримує finish і lookup_card з одним читанням і максимум двома викликами. У випадку збою перевіряти резервну пораду й код причини.
- Для AC-08-03/04 подати коректний JSON із неправильною парою міток. Вимагати 200, фактичні мітки провайдера, needs_review=true, fallback_used=false, error_code=null, один виклик та рівність заявки й коментарів до і після.
- Використовувати локальний MockLLM і SQLite в tmp_path. Тест порівнює відповідь із контрактом і станом БД, без мережевих викликів.
