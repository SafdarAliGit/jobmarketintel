"""Key management and symmetric encryption for stored credentials (Fernet)."""
from __future__ import annotations

import os
import secrets as _secrets
import stat
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from .paths import get_paths


def _restrict(path: Path) -> None:
    if os.name != "nt":
        os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)
    # On Windows the file lives under %APPDATA% which is already user-only.


def _read_or_create(path: Path, factory) -> bytes:
    if path.exists():
        return path.read_bytes().strip()
    path.parent.mkdir(parents=True, exist_ok=True)
    value = factory()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(value)
    _restrict(path)
    return value


def fernet_key() -> bytes:
    return _read_or_create(get_paths().config / "secret.key", Fernet.generate_key)


def django_secret_key() -> str:
    return _read_or_create(get_paths().config / "django.key",
                           lambda: _secrets.token_urlsafe(64).encode()).decode()


def encrypt_str(value: str | None) -> str:
    if not value:
        return ""
    return Fernet(fernet_key()).encrypt(value.encode()).decode()


def decrypt_str(token: str | None) -> str:
    if not token:
        return ""
    try:
        return Fernet(fernet_key()).decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("Stored credential cannot be decrypted (secret key changed?)") from exc


def mask(value: str | None) -> str:
    if not value:
        return ""
    return "••••" + value[-4:] if len(value) > 4 else "••••"
