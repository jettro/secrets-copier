"""Encrypted vault storage."""
from __future__ import annotations

import json
import os
import stat
from datetime import datetime, timezone
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
import base64

VAULT_DIR = Path.home() / ".secrets-copier"
VAULT_FILE = VAULT_DIR / "vault.enc"
SALT_FILE = VAULT_DIR / "salt"

PBKDF2_ITERATIONS = 480_000


def _ensure_dir() -> None:
    VAULT_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)


def _load_salt() -> bytes:
    _ensure_dir()
    if SALT_FILE.exists():
        return SALT_FILE.read_bytes()
    salt = os.urandom(32)
    SALT_FILE.write_bytes(salt)
    SALT_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)
    return salt


def derive_key(master_password: str) -> bytes:
    """Derive a Fernet key from the master password."""
    salt = _load_salt()
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=PBKDF2_ITERATIONS,
    )
    raw = kdf.derive(master_password.encode())
    return base64.urlsafe_b64encode(raw)


def _fernet(key: bytes) -> Fernet:
    return Fernet(key)


def _read_vault(key: bytes) -> dict:
    if not VAULT_FILE.exists():
        return {}
    try:
        encrypted = VAULT_FILE.read_bytes()
        decrypted = _fernet(key).decrypt(encrypted)
        return json.loads(decrypted)
    except InvalidToken:
        raise ValueError("Invalid master password or corrupted vault.")


def _write_vault(data: dict, key: bytes) -> None:
    _ensure_dir()
    plaintext = json.dumps(data, indent=2).encode()
    encrypted = _fernet(key).encrypt(plaintext)
    VAULT_FILE.write_bytes(encrypted)
    VAULT_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)


def vault_exists() -> bool:
    return VAULT_FILE.exists()


def init_vault(key: bytes) -> None:
    """Create an empty vault (first-time setup)."""
    _write_vault({}, key)


def list_entries(key: bytes) -> list[dict]:
    data = _read_vault(key)
    return list(data.values())


def get_entry(key: bytes, name: str, entry_type: str | None = None) -> dict | None:
    data = _read_vault(key)
    # Exact match first
    entry = data.get(name)
    if entry and (entry_type is None or entry["type"] == entry_type):
        return entry
    # Fallback: name + type combo key
    combo = f"{entry_type}:{name}" if entry_type else name
    return data.get(combo)


def add_entry(key: bytes, name: str, entry_type: str, value: str, notes: str = "") -> None:
    data = _read_vault(key)
    entry_key = name
    data[entry_key] = {
        "name": name,
        "type": entry_type,
        "value": value,
        "notes": notes,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _write_vault(data, key)


def update_entry(
    key: bytes,
    name: str,
    value: str | None = None,
    notes: str | None = None,
    entry_type: str | None = None,
) -> dict | None:
    """Update an existing entry's value and/or notes.

    Returns the updated entry, or None if no matching entry exists.
    Preserves the original type and created_at; sets updated_at.
    """
    data = _read_vault(key)
    entry = data.get(name)
    if not entry or (entry_type is not None and entry["type"] != entry_type):
        return None
    if value is not None:
        entry["value"] = value
    if notes is not None:
        entry["notes"] = notes
    entry["updated_at"] = datetime.now(timezone.utc).isoformat()
    data[name] = entry
    _write_vault(data, key)
    return entry


def delete_entry(key: bytes, name: str) -> bool:
    data = _read_vault(key)
    if name in data:
        del data[name]
        _write_vault(data, key)
        return True
    return False


def search_entries(key: bytes, query: str, entry_type: str | None = None, limit: int = 5) -> list[dict]:
    """Fuzzy search entries by name, optionally filtered by type."""
    entries = list_entries(key)
    if entry_type:
        entries = [e for e in entries if e["type"] == entry_type]
    if not query:
        return entries[:limit]

    q = query.lower()

    def score(entry: dict) -> int:
        name = entry["name"].lower()
        if name == q:
            return 100
        if name.startswith(q):
            return 80
        if q in name:
            return 60
        # character subsequence
        pos = 0
        for ch in q:
            idx = name.find(ch, pos)
            if idx == -1:
                return 0
            pos = idx + 1
        return 40

    scored = [(score(e), e) for e in entries]
    scored = [(s, e) for s, e in scored if s > 0]
    scored.sort(key=lambda x: -x[0])
    return [e for _, e in scored[:limit]]
