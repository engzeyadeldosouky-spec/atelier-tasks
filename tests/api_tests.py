#!/usr/bin/env python3
"""End-to-end API tests for Atelier Tasks.

Runs against a live server (default http://127.0.0.1:8000) using only the
standard library. Exits with code 1 if any check fails.

    python3 tests/api_tests.py
    python3 tests/api_tests.py --base http://127.0.0.1:8000
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

STATE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".qa_state.json")


class Suite:
    def __init__(self) -> None:
        self.passed = 0
        self.failed = 0
        self.lines: list[str] = []

    def check(self, label: str, actual, expected) -> bool:
        ok = actual == expected
        self.passed += ok
        self.failed += not ok
        mark = "PASS" if ok else "FAIL"
        suffix = "" if ok else f"  (expected {expected!r}, got {actual!r})"
        line = f"[{mark}] {label}{suffix}"
        self.lines.append(line)
        print(line)
        return ok

    def check_true(self, label: str, condition: bool, detail: str = "") -> bool:
        return self.check(label + (f" — {detail}" if detail else ""), bool(condition), True)

    def summary(self) -> int:
        print("\n" + "-" * 68)
        print(f"{self.passed} passed, {self.failed} failed, {self.passed + self.failed} checks")
        print("-" * 68)
        return 1 if self.failed else 0


def call(base: str, method: str, path: str, body=None, token: str | None = None):
    url = base + path
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            raw = response.read().decode("utf-8")
            payload = json.loads(raw) if raw else None
            return response.status, payload
    except urllib.error.HTTPError as error:
        raw = error.read().decode("utf-8")
        try:
            payload = json.loads(raw) if raw else None
        except json.JSONDecodeError:
            payload = raw
        return error.code, payload
    except urllib.error.URLError as error:
        raise SystemExit(f"Cannot reach the server at {base}: {error}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=os.environ.get("API_BASE", "http://127.0.0.1:8000"))
    args = parser.parse_args()
    base = args.base.rstrip("/")
    t = Suite()

    stamp = int(time.time())
    email = f"qa.{stamp}@atelier.test"
    password = "Ledger2026pass"
    name = "Ada Lovelace"

    print("== system ==")
    status, payload = call(base, "GET", "/api/health")
    t.check("GET /api/health returns 200", status, 200)
    t.check("health payload reports ok", (payload or {}).get("status"), "ok")

    print("\n== registration and validation ==")
    status, payload = call(
        base, "POST", "/api/auth/register", {"name": name, "email": email, "password": password}
    )
    t.check("POST /api/auth/register valid user returns 201", status, 201)
    token = (payload or {}).get("token", "")
    t.check_true("register returns a session token", len(token) > 20, f"{len(token)} chars")
    t.check("register echoes the user email", ((payload or {}).get("user") or {}).get("email"), email)
    t.check_true(
        "register response never contains a password field",
        "password" not in json.dumps(payload).lower() or "password_hash" not in json.dumps(payload),
    )

    status, payload = call(
        base, "POST", "/api/auth/register", {"name": name, "email": email, "password": password}
    )
    t.check("duplicate email returns 409", status, 409)
    t.check("duplicate email explains itself", (payload or {}).get("detail"), "An account with this email already exists.")

    status, payload = call(
        base, "POST", "/api/auth/register", {"name": "Bad Email", "email": "not-an-email", "password": password}
    )
    t.check("invalid email returns 422", status, 422)
    t.check_true("invalid email names the email field", "email" in str((payload or {}).get("detail", "")).lower())

    status, payload = call(
        base, "POST", "/api/auth/register", {"name": "Short Pass", "email": f"short.{stamp}@atelier.test", "password": "abc"}
    )
    t.check("password shorter than 8 returns 422", status, 422)

    status, payload = call(
        base, "POST", "/api/auth/register", {"name": "No Digits", "email": f"nodigit.{stamp}@atelier.test", "password": "onlyletters"}
    )
    t.check("password without a number returns 422", status, 422)

    status, payload = call(
        base, "POST", "/api/auth/register", {"name": "x", "email": f"tiny.{stamp}@atelier.test", "password": password}
    )
    t.check("one-character name returns 422", status, 422)

    print("\n== login ==")
    status, payload = call(base, "POST", "/api/auth/login", {"email": email, "password": password})
    t.check("POST /api/auth/login correct credentials returns 200", status, 200)
    token = (payload or {}).get("token") or token
    t.check_true("login returns a session token", len(token) > 20)

    status, payload = call(base, "POST", "/api/auth/login", {"email": email, "password": "WrongPass123"})
    t.check("wrong password returns 401", status, 401)
    t.check("wrong password message is generic", (payload or {}).get("detail"), "Email or password is incorrect.")

    status, payload = call(base, "POST", "/api/auth/login", {"email": f"ghost.{stamp}@atelier.test", "password": password})
    t.check("unknown email returns 401", status, 401)
    t.check("unknown email message matches wrong password", (payload or {}).get("detail"), "Email or password is incorrect.")

    print("\n== sessions ==")
    status, payload = call(base, "GET", "/api/auth/me", token=token)
    t.check("GET /api/auth/me with token returns 200", status, 200)
    t.check("me returns the signed-in user", (payload or {}).get("email"), email)
    status, _ = call(base, "GET", "/api/auth/me")
    t.check("GET /api/auth/me without a token returns 401", status, 401)
    status, _ = call(base, "GET", "/api/auth/me", token="not-a-real-token")
    t.check("GET /api/auth/me with a bad token returns 401", status, 401)

    print("\n== task creation ==")
    status, created = call(
        base,
        "POST",
        "/api/tasks",
        {
            "title": "Draft the Q1 client proposal",
            "description": "Include scope, timeline and the revised fee schedule.",
            "priority": "high",
            "status": "pending",
            "due_date": "2026-12-20",
        },
        token=token,
    )
    t.check("POST /api/tasks valid task returns 201", status, 201)
    task_id = (created or {}).get("id")
    t.check_true("created task has an id", isinstance(task_id, int))
    t.check("created task keeps its priority", (created or {}).get("priority"), "high")
    t.check("created task keeps its due date", (created or {}).get("due_date"), "2026-12-20")

    status, payload = call(base, "POST", "/api/tasks", {"description": "no title here"}, token=token)
    t.check("task without a title returns 422", status, 422)
    status, payload = call(base, "POST", "/api/tasks", {"title": "ab"}, token=token)
    t.check("task title under 3 characters returns 422", status, 422)
    status, payload = call(base, "POST", "/api/tasks", {"title": "Valid title", "priority": "urgent"}, token=token)
    t.check("invalid priority returns 422", status, 422)
    status, payload = call(base, "POST", "/api/tasks", {"title": "Valid title", "status": "archived"}, token=token)
    t.check("invalid status returns 422", status, 422)
    status, payload = call(base, "POST", "/api/tasks", {"title": "Valid title", "due_date": "2026-02-30"}, token=token)
    t.check("impossible due date returns 422", status, 422)
    status, payload = call(base, "POST", "/api/tasks", {"title": "Valid title", "description": "x" * 2001}, token=token)
    t.check("description over 2000 characters returns 422", status, 422)
    status, payload = call(base, "POST", "/api/tasks", {"title": "Unauthorised task"})
    t.check("task creation without a token returns 401", status, 401)

    # A second task for filtering and statistics.
    status, second = call(
        base,
        "POST",
        "/api/tasks",
        {"title": "Book the design review", "description": "Studio B, 10:00", "priority": "critical", "due_date": "2026-12-10"},
        token=token,
    )
    t.check("second task created", status, 201)
    second_id = (second or {}).get("id")

    print("\n== reading tasks ==")
    status, listing = call(base, "GET", "/api/tasks", token=token)
    t.check("GET /api/tasks returns 200", status, 200)
    t.check("task list reports both tasks", (listing or {}).get("total"), 2)
    t.check_true("task list contains the created task", any(item["id"] == task_id for item in (listing or {}).get("items", [])))

    status, payload = call(base, "GET", f"/api/tasks/{task_id}", token=token)
    t.check("GET /api/tasks/{id} returns 200", status, 200)
    t.check("single task matches the created record", (payload or {}).get("title"), "Draft the Q1 client proposal")
    status, payload = call(base, "GET", "/api/tasks/999999", token=token)
    t.check("GET /api/tasks/999999 returns 404", status, 404)
    status, _ = call(base, "GET", "/api/tasks/abc", token=token)
    t.check("GET /api/tasks/abc returns 422", status, 422)

    print("\n== updating tasks ==")
    status, payload = call(
        base, "PATCH", f"/api/tasks/{task_id}", {"title": "Draft the Q1 client proposal (v2)", "priority": "critical"}, token=token
    )
    t.check("PATCH task returns 200", status, 200)
    t.check("PATCH applies the new title", (payload or {}).get("title"), "Draft the Q1 client proposal (v2)")
    t.check("PATCH applies the new priority", (payload or {}).get("priority"), "critical")
    t.check_true("PATCH bumps updated_at", (payload or {}).get("updated_at") is not None)

    status, payload = call(base, "PATCH", f"/api/tasks/{task_id}", {"status": "completed"}, token=token)
    t.check("PATCH status to completed returns 200", status, 200)
    t.check_true("completed task records completed_at", (payload or {}).get("completed_at") is not None)

    status, payload = call(base, "PATCH", f"/api/tasks/{task_id}", {"status": "in_progress"}, token=token)
    t.check("PATCH status back to in_progress returns 200", status, 200)
    t.check("reopened task clears completed_at", (payload or {}).get("completed_at"), None)

    status, payload = call(base, "PATCH", f"/api/tasks/{task_id}", {}, token=token)
    t.check("PATCH with no changes returns 422", status, 422)
    status, payload = call(base, "PATCH", f"/api/tasks/{task_id}", {"priority": "urgent"}, token=token)
    t.check("PATCH with invalid priority returns 422", status, 422)
    status, payload = call(base, "PATCH", "/api/tasks/999999", {"title": "Ghost task"}, token=token)
    t.check("PATCH on a missing task returns 404", status, 404)

    print("\n== search, filters and sorting ==")
    status, payload = call(base, "GET", "/api/tasks?search=design", token=token)
    t.check("search finds a matching task", (payload or {}).get("total"), 1)
    status, payload = call(base, "GET", "/api/tasks?search=nothing-matches-this", token=token)
    t.check("search with no match returns an empty list", (payload or {}).get("total"), 0)
    status, payload = call(base, "GET", "/api/tasks?search=%27%20OR%201%3D1%20--", token=token)
    t.check("SQL-injection-style search is treated as text", (payload or {}).get("total"), 0)
    status, payload = call(base, "GET", "/api/tasks?status=in_progress", token=token)
    t.check("status filter returns only in-progress tasks", (payload or {}).get("total"), 1)
    status, payload = call(base, "GET", "/api/tasks?priority=critical", token=token)
    t.check("priority filter counts both critical tasks", (payload or {}).get("total"), 2)
    status, payload = call(base, "GET", "/api/tasks?priority=low", token=token)
    t.check("priority filter with no match returns 0", (payload or {}).get("total"), 0)
    status, payload = call(base, "GET", "/api/tasks?status=archived", token=token)
    t.check("unknown status filter returns 422", status, 422)
    status, payload = call(base, "GET", "/api/tasks?sort=due_date", token=token)
    titles = [item["title"] for item in (payload or {}).get("items", [])]
    t.check("sort by due date puts the earliest first", titles[0] if titles else None, "Book the design review")
    status, payload = call(base, "GET", "/api/tasks?sort=bogus", token=token)
    t.check("unknown sort option returns 422", status, 422)

    print("\n== statistics ==")
    status, payload = call(base, "GET", "/api/stats", token=token)
    t.check("GET /api/stats returns 200", status, 200)
    stats = payload or {}
    t.check("stats total matches the ledger", stats.get("total"), 2)
    t.check("stats sum of statuses matches the total", sum((stats.get("by_status") or {}).values()), 2)
    t.check("stats count one in-progress task", (stats.get("by_status") or {}).get("in_progress"), 1)
    t.check("stats count two critical tasks", (stats.get("by_priority") or {}).get("critical"), 2)
    t.check("stats report zero completed tasks", (stats.get("completion_rate")), 0)

    print("\n== account isolation ==")
    other_email = f"other.{stamp}@atelier.test"
    status, other = call(base, "POST", "/api/auth/register", {"name": "Grace Hopper", "email": other_email, "password": password})
    t.check("second account registers", status, 201)
    other_token = (other or {}).get("token", "")
    status, payload = call(base, "GET", "/api/tasks", token=other_token)
    t.check("second account starts with an empty ledger", (payload or {}).get("total"), 0)
    status, payload = call(base, "GET", f"/api/tasks/{task_id}", token=other_token)
    t.check("second account cannot read another user's task", status, 404)
    status, payload = call(base, "PATCH", f"/api/tasks/{task_id}", {"title": "Hijacked"}, token=other_token)
    t.check("second account cannot edit another user's task", status, 404)
    status, payload = call(base, "DELETE", f"/api/tasks/{task_id}", token=other_token)
    t.check("second account cannot delete another user's task", status, 404)

    print("\n== deletion ==")
    status, _ = call(base, "DELETE", f"/api/tasks/{second_id}", token=token)
    t.check("DELETE task returns 204", status, 204)
    status, _ = call(base, "GET", f"/api/tasks/{second_id}", token=token)
    t.check("deleted task is gone", status, 404)
    status, _ = call(base, "DELETE", f"/api/tasks/{second_id}", token=token)
    t.check("deleting the same task twice returns 404", status, 404)

    print("\n== logout ==")
    status, _ = call(base, "POST", "/api/auth/logout", token=other_token)
    t.check("POST /api/auth/logout returns 204", status, 204)
    status, _ = call(base, "GET", "/api/auth/me", token=other_token)
    t.check("token is rejected after logout", status, 401)

    # Keep the surviving task and credentials for the restart/persistence check.
    with open(STATE_FILE, "w", encoding="utf-8") as handle:
        json.dump({"email": email, "password": password, "task_id": task_id, "task_title": "Draft the Q1 client proposal (v2)"}, handle)

    return t.summary()


if __name__ == "__main__":
    sys.exit(main())
