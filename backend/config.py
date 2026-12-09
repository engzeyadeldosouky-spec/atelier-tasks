"""Configuration loaded from environment variables (never hard-coded secrets)."""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


def load_env_file(path: Path) -> None:
    """Load KEY=VALUE pairs from a .env file without pulling in a dependency."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env_file(BASE_DIR / ".env")


class Settings:
    """Runtime settings. Values come from the environment, with safe defaults."""

    def __init__(self) -> None:
        self.app_name = "Atelier Tasks"
        self.secret_key = os.environ.get("SECRET_KEY", "")
        self.session_ttl_hours = int(os.environ.get("SESSION_TTL_HOURS", "168"))
        self.pbkdf2_iterations = int(os.environ.get("PBKDF2_ITERATIONS", "260000"))
        self.timezone = os.environ.get("APP_TIMEZONE", "local")

        raw_path = os.environ.get("DATABASE_PATH", "data/tasks.db")
        database_path = Path(raw_path)
        self.database_path = database_path if database_path.is_absolute() else BASE_DIR / database_path

    def validate(self) -> None:
        if len(self.secret_key) < 32:
            raise RuntimeError(
                "SECRET_KEY is missing or too short. Copy .env.example to .env and set a "
                'random value: python -c "import secrets; print(secrets.token_urlsafe(48))"'
            )


settings = Settings()
