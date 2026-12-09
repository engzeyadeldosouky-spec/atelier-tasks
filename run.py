"""Convenience launcher: `python run.py` starts the API and serves the frontend."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

import uvicorn

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
EXAMPLE_FILE = BASE_DIR / ".env.example"


def ensure_env_file() -> None:
    """Create .env with a generated SECRET_KEY on first run, so nothing secret is committed."""
    if ENV_FILE.exists():
        return
    template = EXAMPLE_FILE.read_text(encoding="utf-8") if EXAMPLE_FILE.exists() else ""
    template = template.replace(
        "SECRET_KEY=replace-me-with-a-long-random-string-at-least-32-chars",
        f"SECRET_KEY={secrets.token_urlsafe(48)}",
    )
    ENV_FILE.write_text(template, encoding="utf-8")
    print(f"Created {ENV_FILE.name} with a freshly generated SECRET_KEY.")


if __name__ == "__main__":
    ensure_env_file()
    uvicorn.run(
        "backend.main:app",
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "8000")),
        reload=False,
    )
