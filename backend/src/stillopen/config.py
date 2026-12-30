"""Settings, read from environment variables with local development defaults."""

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]

# Matches the local-only credentials in docker-compose.yml.
DEFAULT_DATABASE_URL = "postgresql://stillopen:stillopen@127.0.0.1:5432/stillopen"


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def data_dir() -> Path:
    return Path(os.environ.get("STILLOPEN_DATA_DIR", REPO_ROOT / "data"))
