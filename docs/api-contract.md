# REST API Mini Issue Tracker

Версія v0.1. Джерело моделі та бізнес-правил — [requirements.md](requirements.md). Маршрути локального API наведені від кореня. Тіла запитів і відповіді — JSON. `/docs` надається FastAPI як сторінка документації, окремий ресурс предметної області для неї не вводиться.

## Схеми відповіді

| Назва | Поля |
|---|---|
| Health | `status: string`, значення `ok` |
| User | `id: integer`, `name: string` |
| Issue | `id: integer`, `title: string`, `description: string`, `priority: string`, `status: string`, `assignee_id: integer або null`, `created_at: datetime string` |
| Comment | `id: integer`, `issue_id: integer`, `author_id: integer`, `text: string`, `created_at: datetime string` |
| Error | `code: string`, `message: string`, `details: array` елементів з `field: string` та `reason: string` |

У відповідях усі перелічені поля наявні. `details` може бути порожнім. У записах деталей `field` указує на місце помилки, наприклад `body.title`, `query.status` або `path.id`.

## Результати та помилки

| Результат | HTTP | Код Error | Умова |
|---|---|---|---|
| R-01 | 201 | — | Створений і збережений ресурс. |
| R-02, R-03 | 200 | — | Знайдений або оновлений ресурс, успішний повтор стану, звичайний список чи порожній список. |
| R-04 | 404 | ISSUE_NOT_FOUND | Коректний ідентифікатор посилається на відсутню заявку. |
| R-05 | 422 | VALIDATION_ERROR | Некоректний шлях, фільтр або тіло, зокрема невідоме поле тіла, некоректний JSON, неправильний тип чи ідентифікатор поза довідником. |
| R-06 | 409 | STATE_CONFLICT | Операція конфліктує зі станом наявної заявки. |

`{id}` у всіх маршрутах із заявкою є додатним цілим числом у десятковому записі. Некоректний сегмент, наприклад `abc` або `0`, дає 422. Порядок перевірок описано у [вимогах](requirements.md#каталог-результатів). Для запитів із тілом очікується JSON-об’єкт. Поля введення й припустимі значення визначені в [контракті полів](requirements.md#контракт-полів).

## Операції

| Метод і шлях | Path | Query | Body | Успіх | Помилки |
|---|---|---|---|---|---|
| GET /health | — | — | — | 200 Health | — |
| GET /users | — | — | — | 200 User[] | — |
| POST /issues | — | — | title обов’язковий, description і priority необов’язкові | 201 Issue | 422 |
| GET /issues | — | status і priority необов’язкові, разом — AND, кожен можна передати один раз | — | 200 Issue[] | 422 |
| GET /issues/{id} | id | — | — | 200 Issue | 404, 422 |
| PATCH /issues/{id} | id | — | Підмножина title, description, priority, assignee_id за [правилами PATCH](requirements.md#часткове-оновлення) | 200 Issue | 404, 409, 422 |
| PATCH /issues/{id}/status | id | — | Обов’язковий status за [матрицею переходів](requirements.md#життєвий-цикл) | 200 Issue | 404, 409, 422 |
| POST /issues/{id}/comments | id | — | Обов’язкові author_id і text | 201 Comment | 404, 422 |
| GET /issues/{id}/comments | id | — | — | 200 Comment[] | 404, 422 |
| POST /issues/{id}/triage | id | — | — | 200 TriageResponse | 404, 422 |

Відомий параметр фільтра з порожнім значенням або кількома значеннями дає 422. Непідтримуваний query-параметр у `GET /issues` дає 422. `GET /users` повертає фіксований довідник у порядку id.

## Приклади

```http
GET /health
→ 200 {"status":"ok"}

GET /users
→ 200 [{"id":1,"name":"Agent A"},{"id":2,"name":"Agent B"}]
```

```http
POST /issues
{"title":"  Cannot open report  ","priority":"high"}
→ 201 {"id":7,"title":"Cannot open report","description":"","priority":"high","status":"OPEN","assignee_id":null,"created_at":"2026-12-11T11:00:00Z"}

POST /issues
{"title":"  Hi  "}
→ 422 {"code":"VALIDATION_ERROR","message":"Некоректні вхідні дані","details":[{"field":"body.title","reason":"Потрібно від 3 до 120 символів після trim"}]}

GET /issues?status=OPEN&priority=high
→ 200 [{"id":7,"title":"Cannot open report","description":"","priority":"high","status":"OPEN","assignee_id":null,"created_at":"2026-12-11T11:00:00Z"}]

GET /issues/7
→ 200 {"id":7,"title":"Cannot open report","description":"","priority":"high","status":"OPEN","assignee_id":null,"created_at":"2026-12-11T11:00:00Z"}

GET /issues/999
→ 404 {"code":"ISSUE_NOT_FOUND","message":"Заявку не знайдено","details":[]}
```

```http
PATCH /issues/7
{"assignee_id":2}
→ 200 {"id":7,"title":"Cannot open report","description":"","priority":"high","status":"OPEN","assignee_id":2,"created_at":"2026-12-11T11:00:00Z"}

PATCH /issues/7/status
{"status":"CLOSED"}
→ 200 {"id":7,"title":"Cannot open report","description":"","priority":"high","status":"CLOSED","assignee_id":2,"created_at":"2026-12-11T11:00:00Z"}

PATCH /issues/7/status
{"status":"OPEN"}
→ 409 {"code":"STATE_CONFLICT","message":"Поточний статус не допускає цей перехід","details":[{"field":"body.status","reason":"Перехід CLOSED → OPEN заборонений"}]}
```

```http
POST /issues/7/comments
{"author_id":1,"text":"Виправлення перевірено"}
→ 201 {"id":13,"issue_id":7,"author_id":1,"text":"Виправлення перевірено","created_at":"2026-12-11T11:02:00Z"}

POST /issues/7/comments
{"author_id":3,"text":"Виправлення перевірено"}
→ 422 {"code":"VALIDATION_ERROR","message":"Некоректні вхідні дані","details":[{"field":"body.author_id","reason":"Допустимі ідентифікатори 1 або 2"}]}

GET /issues/7/comments
→ 200 [{"id":13,"issue_id":7,"author_id":1,"text":"Виправлення перевірено","created_at":"2026-12-11T11:02:00Z"}]
```

Текст повідомлень у прикладах ілюстративний. Автоматичні перевірки спираються на HTTP-статус, структуру, `code` та ідентифікатор поля.


## Рекомендація FR-08

POST /issues/{id}/triage читає збережені title й description. Позитивний id, якого немає в базі, дає 404 і код ISSUE_NOT_FOUND. Для наявної заявки виклик повертає 200 і не змінює її поля та коментарі.

| Поле | Тип і значення |
|---|---|
| issue_id | Цілий id наявної заявки. |
| suggestion | Рівно category (account, backend, frontend, other), priority (low, medium, high), summary (1–160 символів після trim). |
| source | mock або rule_based. |
| fallback_used, error_code | false і null при відповіді провайдера. true і disabled, invalid_output, timeout або unavailable при відповіді за правилами. |
| needs_review | Завжди true. |
| retrieved_card_ids | ID карток, текст яких передано провайдеру. Без передачі тексту повертається []. |
| latency_ms | Невід’ємний час обробки поради в мілісекундах. |

```json
{
  "issue_id": 7,
  "suggestion": {"category": "frontend", "priority": "low", "summary": "Рамка відрізняється від макета."},
  "source": "rule_based",
  "fallback_used": true,
  "error_code": "disabled",
  "needs_review": true,
  "retrieved_card_ids": [],
  "latency_ms": 0.304
}
```

Повідомлення lookup_card і finish належать до внутрішнього обміну. Режими задаються під час запуску застосунку. Для зміни пріоритету після перегляду рекомендації застосовується PATCH /issues/{id}.
