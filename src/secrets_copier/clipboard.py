"""Cross-platform clipboard support."""
from __future__ import annotations


def copy(text: str) -> bool:
    """Copy text to clipboard. Returns True on success, False if unavailable."""
    try:
        import pyperclip
        pyperclip.copy(text)
        return True
    except Exception:
        return False
