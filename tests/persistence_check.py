#!/usr/bin/env python3
"""Verify that data written before a server restart is still there afterwards.

Run tests/api_tests.py first; it leaves the credentials in .qa_state.json.
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from api_tests import STATE_FILE, call  # noqa: E402


def main() -> int:
    base = os.environ.get("API_BASE", "http://127.0.0.1:8000").rstrip("/")
    with open(STATE_FILE, encoding="utf-8") as handle:
        state = json.load(handle)

    failures = 0

    def check(label, actual, expected):
        nonlocal failures
        ok = actual == expected
        failures += not ok
        print(f"[{'PASS' if ok else 'FAIL'}] {label}" + ("" if ok else f"  (expected {expected!r}, got {actual!r})"))

    status, payload = call(base, "POST", "/api/auth/login", {"email": state["email"], "password": state["password"]})
    check("the account still exists after restart (login 200)", status, 200)
    token = (payload or {}).get("token", "")

    status, payload = call(base, "GET", "/api/tasks", token=token)
    check("tasks survive the restart", (payload or {}).get("total"), 1)
    items = (payload or {}).get("items", [])
    check("the edited title survives the restart", items[0]["title"] if items else None, state["task_title"])
    check("the edited priority survives the restart", items[0]["priority"] if items else None, "critical")
    check("the edited status survives the restart", items[0]["status"] if items else None, "in_progress")

    status, payload = call(base, "GET", "/api/stats", token=token)
    check("statistics are rebuilt from the database", (payload or {}).get("total"), 1)

    print(f"\n{'All persistence checks passed.' if not failures else f'{failures} persistence check(s) failed.'}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
