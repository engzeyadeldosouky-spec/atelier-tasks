"""Task CRUD, search and filtering. Every query is scoped to the signed-in user."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from ..clock import today
from ..database import get_connection
from ..deps import get_current_user
from ..models import TaskCreate, TaskListOut, TaskOut, TaskUpdate
from ..security import iso, utc_now

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

PRIORITY_ORDER = "CASE priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END"
SORT_OPTIONS = {
    "created_desc": "created_at DESC, id DESC",
    "created_asc": "created_at ASC, id ASC",
    "due_date": "CASE WHEN due_date IS NULL THEN 1 ELSE 0 END, due_date ASC, id DESC",
    "priority": f"{PRIORITY_ORDER}, created_at DESC",
    "title": "title COLLATE NOCASE ASC",
}


def _serialise(row) -> TaskOut:
    due_date = row["due_date"]
    is_overdue = bool(
        due_date and row["status"] != "completed" and due_date < today().isoformat()
    )
    return TaskOut(
        id=row["id"],
        title=row["title"],
        description=row["description"],
        priority=row["priority"],
        status=row["status"],
        due_date=due_date,
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        completed_at=row["completed_at"],
        is_overdue=is_overdue,
    )


def _fetch_task(connection, task_id: int, user_id: int):
    row = connection.execute(
        "SELECT * FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    return row


@router.get("", response_model=TaskListOut)
def list_tasks(
    search: Optional[str] = Query(default=None, max_length=120),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    sort: str = Query(default="created_desc"),
    current_user: dict = Depends(get_current_user),
) -> TaskListOut:
    if status_filter and status_filter not in {"pending", "in_progress", "completed"}:
        raise HTTPException(status_code=422, detail="Unknown status filter.")
    if priority and priority not in {"low", "medium", "high", "critical"}:
        raise HTTPException(status_code=422, detail="Unknown priority filter.")
    if sort not in SORT_OPTIONS:
        raise HTTPException(status_code=422, detail="Unknown sort option.")

    clauses = ["user_id = ?"]
    params: list = [current_user["id"]]

    if search:
        term = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        clauses.append("(title LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\')")
        params.extend([f"%{term}%", f"%{term}%"])
    if status_filter:
        clauses.append("status = ?")
        params.append(status_filter)
    if priority:
        clauses.append("priority = ?")
        params.append(priority)

    where = " AND ".join(clauses)
    with get_connection() as connection:
        rows = connection.execute(
            f"SELECT * FROM tasks WHERE {where} ORDER BY {SORT_OPTIONS[sort]}", params
        ).fetchall()

    items = [_serialise(row) for row in rows]
    return TaskListOut(items=items, total=len(items))


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, current_user: dict = Depends(get_current_user)) -> TaskOut:
    now = iso(utc_now())
    completed_at = now if payload.status == "completed" else None
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO tasks
                (user_id, title, description, priority, status, due_date, created_at, updated_at, completed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                current_user["id"],
                payload.title,
                payload.description,
                payload.priority,
                payload.status,
                payload.due_date.isoformat() if payload.due_date else None,
                now,
                now,
                completed_at,
            ),
        )
        row = _fetch_task(connection, int(cursor.lastrowid), current_user["id"])
    return _serialise(row)


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: int, current_user: dict = Depends(get_current_user)) -> TaskOut:
    with get_connection() as connection:
        row = _fetch_task(connection, task_id, current_user["id"])
    return _serialise(row)


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int, payload: TaskUpdate, current_user: dict = Depends(get_current_user)
) -> TaskOut:
    with get_connection() as connection:
        row = _fetch_task(connection, task_id, current_user["id"])

        updates: dict = {}
        if payload.title is not None:
            updates["title"] = payload.title
        if payload.description is not None:
            updates["description"] = payload.description
        if payload.priority is not None:
            updates["priority"] = payload.priority
        if payload.due_date is not None:
            updates["due_date"] = payload.due_date.isoformat()
        elif payload.clear_due_date:
            updates["due_date"] = None
        if payload.status is not None:
            updates["status"] = payload.status
            if payload.status == "completed":
                updates["completed_at"] = row["completed_at"] or iso(utc_now())
            else:
                updates["completed_at"] = None

        if not updates:
            raise HTTPException(
                status_code=422,
                detail="No changes were supplied.",
            )

        updates["updated_at"] = iso(utc_now())
        assignments = ", ".join(f"{column} = ?" for column in updates)
        connection.execute(
            f"UPDATE tasks SET {assignments} WHERE id = ? AND user_id = ?",
            [*updates.values(), task_id, current_user["id"]],
        )
        row = _fetch_task(connection, task_id, current_user["id"])
    return _serialise(row)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, current_user: dict = Depends(get_current_user)) -> Response:
    with get_connection() as connection:
        _fetch_task(connection, task_id, current_user["id"])
        connection.execute(
            "DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, current_user["id"])
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
