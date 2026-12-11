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
