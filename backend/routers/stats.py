"""Dashboard statistics."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ..clock import today
from ..database import get_connection
from ..deps import get_current_user
from ..models import StatsOut

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("", response_model=StatsOut)
def dashboard_stats(current_user: dict = Depends(get_current_user)) -> StatsOut:
    current_day = today().isoformat()
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT status, priority, due_date FROM tasks WHERE user_id = ?",
            (current_user["id"],),
        ).fetchall()

    by_status = {"pending": 0, "in_progress": 0, "completed": 0}
    by_priority = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    overdue = 0
    due_today = 0

    for row in rows:
        by_status[row["status"]] = by_status.get(row["status"], 0) + 1
        by_priority[row["priority"]] = by_priority.get(row["priority"], 0) + 1
        due_date = row["due_date"]
        if due_date and row["status"] != "completed":
            if due_date < current_day:
                overdue += 1
            elif due_date == current_day:
                due_today += 1

    total = len(rows)
    completion_rate = round(by_status["completed"] / total * 100) if total else 0

    return StatsOut(
        total=total,
        today=current_day,
        by_status=by_status,
        by_priority=by_priority,
        overdue=overdue,
        due_today=due_today,
        completion_rate=completion_rate,
    )
