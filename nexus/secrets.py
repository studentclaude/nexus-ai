"""API anahtarlarının yerel ve güvenli saklanması.

Öncelik: işletim sistemi anahtarlığı (Windows Credential Manager, `keyring`).
Anahtarlık yoksa kullanıcı profilindeki, yalnızca sahibine açık (0600) bir dosyaya düşer.
Anahtarlar hiçbir zaman ayar dosyasına, günlüğe veya veritabanına yazılmaz.
"""
from __future__ import annotations

import json
import os
from typing import Optional

from .paths import data_dir

SERVICE = "NexusAI"
_ENV = {"gemini_api_key": "GEMINI_API_KEY"}


def _file():
    return data_dir() / "secrets.json"


def _read_file() -> dict:
    try:
        return json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_file(d: dict) -> None:
    p = _file()
    p.write_text(json.dumps(d), encoding="utf-8")
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass


def _keyring():
    try:
        import keyring
        from keyring.backends import fail
        if isinstance(keyring.get_keyring(), fail.Keyring):
            return None
        return keyring
    except Exception:
        return None


def get_secret(name: str) -> Optional[str]:
    kr = _keyring()
    if kr:
        try:
            v = kr.get_password(SERVICE, name)
            if v:
                return v
        except Exception:
            pass
    v = _read_file().get(name)
    if v:
        return v
    env = _ENV.get(name)
    return os.environ.get(env) if env else None


def set_secret(name: str, value: str) -> str:
    """Kaydeder; kullanılan depoyu döndürür ('keyring' | 'file')."""
    kr = _keyring()
    if kr:
        try:
            kr.set_password(SERVICE, name, value)
            d = _read_file()
            if name in d:
                d.pop(name)
                _write_file(d)
            return "keyring"
        except Exception:
            pass
    d = _read_file()
    d[name] = value
    _write_file(d)
    return "file"


def delete_secret(name: str) -> None:
    kr = _keyring()
    if kr:
        try:
            kr.delete_password(SERVICE, name)
        except Exception:
            pass
    d = _read_file()
    if d.pop(name, None) is not None:
        _write_file(d)
