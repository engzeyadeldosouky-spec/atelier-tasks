# Atelier Tasks

A task management system built with FastAPI, SQLite and vanilla JavaScript. It has its own
account system, a REST API, and a front end styled like a printed ledger: dark navy, warm
ivory, serif headings and hairline rules instead of the usual dashboard chrome.

---

## Contents

1. [What it does](#what-it-does)
2. [Technology](#technology)
3. [Folder structure](#folder-structure)
4. [Installation](#installation)
5. [Running the app](#running-the-app)
6. [Configuration](#configuration)
7. [API documentation](#api-documentation)
8. [Security notes](#security-notes)
9. [Testing](#testing)
10. [Known limitations](#known-limitations)

---

## What it does

| Requirement | Where it lives |
| --- | --- |
| Registration and login | `backend/routers/auth.py`, `frontend/index.html` |
| Secure password hashing | `backend/security.py` (PBKDF2-HMAC-SHA256, 260k iterations, per-user salt) |
| Create, edit, delete, view tasks | `backend/routers/tasks.py`, `frontend/assets/js/dashboard.js` |
| Priorities: Low, Medium, High, Critical | `tasks.priority` column with a CHECK constraint, priority tags in the UI |
| Statuses: Pending, In Progress, Completed | `tasks.status` column, status pills, completed rows struck through |
| Search and filter | `GET /api/tasks?search=&status=&priority=&sort=` |
| Dashboard statistics | `backend/routers/stats.py`, four statistic cards |
| Responsive design | `frontend/assets/css/styles.css` (breakpoints at 1080, 900 and 720 px) |
| Form validation and error messages | Pydantic models in `backend/models.py` plus field-level checks in the browser |
| Persistent storage | SQLite file at `data/tasks.db`, created on first run |

Small details worth knowing: overdue tasks are marked in oxblood, tasks due today read
"Today", the row check circle completes a task in one click, and Escape closes any dialog.

## Design

Four colours, used as a system rather than a decoration:

| Colour | Role |
| --- | --- |
| `#18232D` navy | Sidebar and brand panel, primary text, the Critical tag, completed check circles |
| `#34495E` slate | Secondary text, Medium and Low outlines, the Pending dot, delete actions |
| `#C5A46D` gold | Selected nav rail, High tag fill, overdue badge, modal top rule, focus rings |
| `#F5F0E6` ivory | Page background, card surfaces, text on navy |

Everything else in `styles.css` is a tint or alpha of those four. Typography is Cormorant
Garamond for headings and numerals, Inter for interface text, with Georgia and the system
sans as fallbacks if the web fonts cannot load. Structure comes from hairlines and spacing
rather than boxes and shadows; motion is limited to short rises and fades, and is disabled
under `prefers-reduced-motion`.

## Technology

- **Backend:** Python 3.10+, FastAPI, Uvicorn, SQLite through the standard `sqlite3` module.
- **Frontend:** HTML, CSS and vanilla JavaScript. No framework, no build step.
- **Auth:** bearer session tokens (32 random bytes, stored only as a keyed SHA-256 hash).

## Folder structure

```
task-manager/
├── backend/
│   ├── __init__.py
│   ├── clock.py              # single definition of "today" for due dates
│   ├── config.py             # environment-driven settings, .env loader
│   ├── database.py           # connection handling and schema
│   ├── deps.py               # authentication dependency
│   ├── main.py               # app assembly, error handling, static files
│   ├── models.py             # Pydantic request/response schemas
│   ├── security.py           # password hashing and token helpers
│   └── routers/
│       ├── __init__.py
│       ├── auth.py           # register, login, me, logout
│       ├── stats.py          # dashboard statistics
│       └── tasks.py          # task CRUD, search, filter, sort
├── frontend/
│   ├── index.html            # sign in / create account
│   ├── dashboard.html        # task board
│   └── assets/
│       ├── css/styles.css    # design system
│       └── js/
│           ├── api.js        # API client and session storage
│           ├── ui.js         # shared helpers: elements, toasts, dates
│           ├── login.js      # auth screen behaviour
│           └── dashboard.js  # board, filters, task form
├── tests/
│   ├── api_tests.py          # 78 end-to-end API checks
│   └── persistence_check.py  # data survives a restart
├── data/                     # SQLite database (created at runtime, not committed)
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
└── run.py                    # starts the server, creates .env on first run
```

## Installation

```bash
# 1. Move into the project
cd task-manager

# 2. Create a virtual environment
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create your environment file
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
# paste that value into SECRET_KEY in .env
```

`run.py` will create `.env` for you with a generated secret if you skip step 4, so the app
starts either way.

## Running the app

```bash
python run.py
```

Then open <http://127.0.0.1:8000>. Register an account, and you land on the dashboard.

Other ways to start it:

```bash
# Standard uvicorn command
uvicorn backend.main:app --reload

# Different port
PORT=9000 python run.py

# Reachable from another machine on your network
HOST=0.0.0.0 python run.py
```

Interactive API docs are generated by FastAPI at <http://127.0.0.1:8000/docs>.

## Configuration

All settings come from the environment, or from `.env` next to `run.py`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `SECRET_KEY` | none, required | Keys the session-token hash. At least 32 characters. |
| `DATABASE_PATH` | `data/tasks.db` | SQLite file location. Relative paths resolve from the project root. |
| `SESSION_TTL_HOURS` | `168` | How long a session token stays valid. |
| `PBKDF2_ITERATIONS` | `260000` | Password hashing work factor. |
| `APP_TIMEZONE` | `local` | Zone used to decide what "today" means for due dates. `local` follows the machine; or name one, e.g. `Europe/London`. |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Bind address used by `run.py`. |

`.env` is listed in `.gitignore`. No secret is ever written into the code.

## API documentation

Base URL: `http://127.0.0.1:8000`. Every request and response body is JSON. Authenticated
endpoints expect the header `Authorization: Bearer <token>`.

### System

| Method | Path | Description |
| --- | --- | --- |
| GET | `/api/health` | Liveness check. Returns `{"status":"ok","app":"Atelier Tasks","version":"1.0.0"}`. |

### Authentication

| Method | Path | Body | Success | Errors |
| --- | --- | --- | --- | --- |
| POST | `/api/auth/register` | `name`, `email`, `password` | `201` `{token, user}` | `409` email taken, `422` invalid input |
| POST | `/api/auth/login` | `email`, `password` | `200` `{token, user}` | `401` bad credentials, `422` invalid input |
| GET | `/api/auth/me` | none | `200` `{id, name, email, created_at}` | `401` missing or expired token |
| POST | `/api/auth/logout` | none | `204` | `401` |

Validation rules: name 2–80 characters, a valid email address, password 8–128 characters
with at least one letter and one number.

```bash
curl -s -X POST http://127.0.0.1:8000/api/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"name":"Ada Lovelace","email":"ada@example.com","password":"Ledger2026pass"}'
```

```json
{
  "token": "1J0m2oV0m3yQ0m5b0Yw4m9Q2m1m8Q2m4",
  "user": {"id": 1, "name": "Ada Lovelace", "email": "ada@example.com", "created_at": "2026-12-08T22:31:07+00:00"}
}
```

### Tasks

| Method | Path | Description |
| --- | --- | --- |
| GET | `/api/tasks` | List the signed-in user's tasks. Query: `search`, `status`, `priority`, `sort`. |
| POST | `/api/tasks` | Create a task. Returns `201` with the task. |
| GET | `/api/tasks/{id}` | One task, or `404`. |
| PATCH | `/api/tasks/{id}` | Partial update. Returns the updated task. |
| DELETE | `/api/tasks/{id}` | `204`, or `404`. |

Task fields:

| Field | Type | Rules |
| --- | --- | --- |
| `title` | string | 3–120 characters, whitespace collapsed. Required. |
| `description` | string | Up to 2000 characters. Optional, defaults to `""`. |
| `priority` | string | `low`, `medium`, `high`, `critical`. Defaults to `medium`. |
| `status` | string | `pending`, `in_progress`, `completed`. Defaults to `pending`. |
| `due_date` | date | `YYYY-MM-DD`, or `null`. |
| `clear_due_date` | boolean | Write-only, `PATCH` only: set `true` to remove a due date. |

List query parameters:

| Parameter | Values | Notes |
| --- | --- | --- |
| `search` | text | Case-insensitive match on title and notes. `%` and `_` are treated literally. |
| `status` | `pending`, `in_progress`, `completed` | Anything else returns `422`. |
| `priority` | `low`, `medium`, `high`, `critical` | Anything else returns `422`. |
| `sort` | `created_desc` (default), `created_asc`, `due_date`, `priority`, `title` | Unknown values return `422`. |

```bash
TOKEN="paste-token-here"

curl -s -X POST http://127.0.0.1:8000/api/tasks \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"Draft the Q1 proposal","description":"Scope, timeline, fees.","priority":"high","due_date":"2026-12-20"}'
```

```json
{
  "id": 1,
  "title": "Draft the Q1 proposal",
  "description": "Scope, timeline, fees.",
  "priority": "high",
  "status": "pending",
  "due_date": "2026-12-20",
  "created_at": "2026-12-08T22:35:12+00:00",
  "updated_at": "2026-12-08T22:35:12+00:00",
  "completed_at": null,
  "is_overdue": false
}
```

```bash
curl -s "http://127.0.0.1:8000/api/tasks?status=in_progress&sort=due_date" -H "Authorization: Bearer $TOKEN"
curl -s -X PATCH http://127.0.0.1:8000/api/tasks/1 -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"status":"completed"}'
curl -s -X DELETE http://127.0.0.1:8000/api/tasks/1 -H "Authorization: Bearer $TOKEN" -i
```

### Statistics

| Method | Path | Description |
| --- | --- | --- |
| GET | `/api/stats` | Counts for the dashboard. |

```json
{
  "total": 8,
  "today": "2026-12-09",
  "by_status": {"pending": 4, "in_progress": 2, "completed": 2},
  "by_priority": {"low": 1, "medium": 2, "high": 3, "critical": 2},
  "overdue": 1,
  "due_today": 0,
  "completion_rate": 25
}
```

### Error format

Validation errors return `422` with a readable message and a per-field list:

```json
{
  "detail": "Email: Enter a valid email address.",
  "errors": [{"field": ["body", "email"], "message": "Value error, Enter a valid email address."}]
}
```

Other errors use `{"detail": "Task not found."}` with the matching status code.

## Security notes

- Passwords are hashed with PBKDF2-HMAC-SHA256, 260,000 iterations, a 16-byte random salt
  per password, and compared with `hmac.compare_digest`.
- Session tokens are 32 random bytes. The database stores only a keyed SHA-256 hash of the
  token, so a copy of the database cannot be used to replay a session.
- Login answers identically for an unknown email and a wrong password, and hashes a dummy
  value when the user does not exist, so response time does not reveal registered emails.
- Every task query is scoped by `user_id`; another account's task returns `404`, not `403`,
  so task ids leak nothing.
- All SQL uses parameter binding. The one place a column name is interpolated (sort order)
  comes from a fixed allow-list.
- The front end writes user text with `textContent`, never `innerHTML`, so a task title
  cannot inject markup.
- Secrets live in `.env`, which is git-ignored. Nothing sensitive is logged.

## Testing

The test suite talks to a running server over HTTP, exactly as a browser would.

```bash
# Terminal 1
python run.py

# Terminal 2
python tests/api_tests.py        # 78 checks
python tests/persistence_check.py
```

`api_tests.py` covers registration, duplicate and invalid sign-ups, login success and
failure, token handling, full CRUD, every validation rule, search, each filter, each sort
order, statistics, account isolation, deletion and logout. `persistence_check.py` logs back
in after a restart and confirms the tasks and their edits are still there.

The last run of this project: **78 of 78 checks passed**, persistence checks passed, and the
UI flow (register, create eight tasks through the form, filter, edit, delete) was driven in
Chrome with no console errors.

## Known limitations

- No email verification, password reset, or account deletion. Accounts are created with a
  password and nothing else.
- No login rate limiting or lockout. Put the app behind a reverse proxy with throttling if
  it faces the internet.
- Sessions live in `localStorage`. That keeps the API free of CSRF concerns (no cookies),
  but any script injected into the page could read the token, so keep third-party scripts
  out of the front end.
- SQLite is a single-writer database. Fine for personal or small-team use; a heavier
  deployment wants PostgreSQL.
- The task list is not paginated. It stays comfortable to a few thousand tasks.
- No drag-and-drop reordering, subtasks, attachments, or reminders.
- One user cannot share a task or a board with another account.
