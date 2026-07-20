"""Session caching for master password unlock."""
from __future__ import annotations

import json
import stat
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

VAULT_DIR = Path.home() / ".secrets-copier"
SESSION_FILE = VAULT_DIR / "session"
CONFIG_FILE = VAULT_DIR / "config.toml"

DEFAULT_TIMEOUT_MINUTES = 60

DEFAULT_CONFIG = """\
[session]
timeout_minutes = 60
"""


def _ensure_config() -> None:
    VAULT_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(DEFAULT_CONFIG)
        CONFIG_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)


def get_timeout_minutes() -> int:
    _ensure_config()
    try:
        with open(CONFIG_FILE, "rb") as f:
            config = tomllib.load(f)
        return int(config.get("session", {}).get("timeout_minutes", DEFAULT_TIMEOUT_MINUTES))
    except Exception:
        return DEFAULT_TIMEOUT_MINUTES


def save_session(key: bytes) -> None:
    """Persist the derived key for the configured session duration."""
    VAULT_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
    minutes = get_timeout_minutes()
    expires_at = (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()
    data = {
        "key": key.decode(),
        "expires_at": expires_at,
    }
    SESSION_FILE.write_text(json.dumps(data))
    SESSION_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)


def load_session() -> bytes | None:
    """Return cached key if session is still valid, else None."""
    if not SESSION_FILE.exists():
        return None
    try:
        data = json.loads(SESSION_FILE.read_text())
        expires_at = datetime.fromisoformat(data["expires_at"])
        if datetime.now(timezone.utc) < expires_at:
            return data["key"].encode()
    except Exception:
        pass
    clear_session()
    return None


def clear_session() -> None:
    """Delete the session file."""
    if SESSION_FILE.exists():
        SESSION_FILE.unlink()


def session_active() -> bool:
    return load_session() is not None
