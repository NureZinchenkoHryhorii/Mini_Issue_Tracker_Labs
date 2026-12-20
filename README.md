# Mini Issue Tracker

Наскрізний проєкт лабораторних робіт з дисципліни «Штучний інтелект у програмній інженерії».

- **Команда** — Григорій Зінченко та Тимофій Кадигроб, ПЗПІ-23-9.
- **Поточний етап** — ЛР3, локальний REST API на FastAPI та SQLite.
- **Середовище** — Python 3.11, перевірено на 3.11.5.

## Установлення та запуск

У Windows PowerShell, з кореня репозиторію.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1
```

Для Linux/macOS використовуйте `python3.11 -m venv .venv` та `.venv/bin/python` замість шляху Windows. Після запуску відкрийте [документацію API](http://127.0.0.1:8000/docs). Робоча база створюється в `data/app.db`. Під час повторного запуску з тим самим файлом записи зберігаються.

## Приклад API

```powershell
$base = 'http://127.0.0.1:8000'
$issue = Invoke-RestMethod -Method Post -Uri "$base/issues" -ContentType 'application/json' `
  -Body (@{ title = 'Cannot open report'; priority = 'high' } | ConvertTo-Json -Compress)
$issue
Invoke-RestMethod -Uri "$base/issues?status=OPEN&priority=high"
```

Мінімальна заявка потребує `title`. Після створення статус дорівнює `OPEN`. Два параметри списку працюють за AND. У навчальному сервісі використовуються фіксований довідник Agent A та Agent B і синтетичні дані. Рекомендації AI заплановано на ЛР4.

## Перевірки

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check app tests --select E4,E7,E9,F,I
```

Тести запускають FastAPI через TestClient, а кожен сценарій працює зі своїм тимчасовим файлом SQLite.

## Артефакти

| Артефакт | Зміст |
|---|---|
| [docs/requirements.md](docs/requirements.md) | FR, user stories, критерії приймання, NFR, модель полів, переходи, PATCH і журнал уточнень |
| [docs/architecture.md](docs/architecture.md) | Компоненти, сутності, межа підключення AI та два ADR |
| [docs/api-contract.md](docs/api-contract.md) | Дев’ять REST-операцій, запити, відповіді та помилки |
| [docs/traceability.csv](docs/traceability.csv) | Зв’язки вимог із критеріями, компонентами, API та реалізованими тестами |
| [docs/ai-log.md](docs/ai-log.md) | Взаємодія з AI та перевірка пропозицій |
| [docs/lab-01.md](docs/lab-01.md) | Звіт, розподіл роботи, стан рев’ю та підготовка до захисту |
| [docs/lab-02.md](docs/lab-02.md) | Реалізація, результати перевірок та історія контрольованого AI-патча |
| [docs/lab-03.md](docs/lab-03.md) | Контрактні тести, контрольовані мутації, діагностика та метрики |
| [docs/experiment-lr2.csv](docs/experiment-lr2.csv) | Протокол перевірки предикатів і статус експерименту |
| [tracker-slice](.agents/skills/tracker-slice/SKILL.md) | Процедура обмеженої зміни й посилання на критерії |

Артефакти підготовлено для наскрізного репозиторію ЛР1–ЛР4. Попередня [UX/UI-практична](https://github.com/NureZinchenkoHryhorii/Mini_Issue_Tracker_UX_UI) слугує прикладом структури та командної роботи. Правила цієї лабораторної визначено її методичними матеріалами.

## Правила рекомендації ЛР4

Кожна картка отримує один бал за кожен збіг слова або початку слова в назві й описі. Кількаслівний ключ збігається з послідовністю слів. Пошук бере до двох карток із додатними балами. Нічиї розв’язуються в порядку account, backend, frontend, other. Без збігів обирається C-OTHER.

Класифікатор використовує категорію першої картки. Якщо в тексті прямо описано порушення доступу, обирається account. Пріоритет за замовчуванням — medium. Для high потрібна ознака втрати даних, порушення доступу або сукупність ознак блокування для всіх без обхідного шляху. Для low використовуються ознаки косметичної проблеми, побажання чи справної роботи функцій. Підсумок бере короткий витяг із опису, а за порожнього опису — назву. Ідентифікатори й еталонні мітки прикладів до класифікатора та пошуку не передаються.
