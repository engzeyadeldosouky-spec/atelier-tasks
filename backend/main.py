"""FastAPI application entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import FRONTEND_DIR, settings
from .database import init_db
from .routers import auth, stats, tasks

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("atelier-tasks")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate()
    init_db()
    logger.info("Database ready at %s", settings.database_path)
    yield


app = FastAPI(
    title=settings.app_name,
    description="Task management API: authentication, task CRUD, search, filtering and statistics.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(stats.router)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    """Return one readable message instead of Pydantic's nested error array."""
    errors = exc.errors()
    message = "Some fields need attention."
    if errors:
        first = errors[0]
        field = ".".join(str(part) for part in first.get("loc", [])[1:]) or "input"
        detail = str(first.get("msg", "")).replace("Value error, ", "")
        message = f"{field.capitalize()}: {detail}" if field != "input" else detail
    return JSONResponse(
        status_code=422,
        content={
            "detail": message,
            "errors": [{"field": e.get("loc", []), "message": e.get("msg")} for e in errors],
        },
    )


@app.get("/api/health", tags=["system"])
def health() -> dict:
    return {"status": "ok", "app": settings.app_name, "version": app.version}


app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html", headers={"Cache-Control": "no-cache"})


@app.get("/dashboard", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "dashboard.html", headers={"Cache-Control": "no-cache"})
