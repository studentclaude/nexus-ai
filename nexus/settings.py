"""Kullanıcı ayarları (JSON, atomik yazma). API anahtarları burada TUTULMAZ (bkz. secrets.py)."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from .paths import data_dir

DEFAULTS: dict[str, Any] = {
    "theme": "dark",                      # dark | light
    "provider": "none",                   # none | ollama | gemini
    "ollama_url": "http://localhost:11434",
    "ollama_model": "qwen2.5:3b",
    "ollama_vision_model": "qwen2.5vl:3b",
    "gemini_model": "gemini-2.5-flash",
    "temperature": 0.4,
    "context_messages": 12,               # AI'ya gönderilen son mesaj sayısı
    "ai_confirm_all": True,               # AI önerdiği HER işlemde onay iste
    "confirm_all": False,                 # güvenli işlemlerde de onay iste
    "minimize_to_tray": True,
    "start_minimized": False,
    "voice_reply": False,                 # sesli yanıt
    "voice_model": "small",               # faster-whisper model boyutu
    "doc_max_chars": 12000,
    "status_poll_ms": 2000,
    "custom_apps": {},                    # ad -> tam yol (kullanıcı tanımlı)
    "shortcuts": {
        "focus_input": "Ctrl+L",
        "new_chat": "Ctrl+N",
        "voice": "Ctrl+M",
        "emergency_stop": "Ctrl+Shift+Esc",
        "global_toggle": "Ctrl+Alt+N",
        "global_stop": "Ctrl+Alt+Q",
    },
    "global_hotkeys": True,
}


class Settings:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else data_dir() / "settings.json"
        self._lock = threading.RLock()
        self._data: dict[str, Any] = json.loads(json.dumps(DEFAULTS))
        self._load()

    def _load(self) -> None:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for k, v in raw.items():
                    if isinstance(v, dict) and isinstance(self._data.get(k), dict):
                        self._data[k].update(v)
                    else:
                        self._data[k] = v
        except (OSError, ValueError):
            pass

    def get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            return self._data.get(key, default)

    def __getitem__(self, key: str) -> Any:
        return self.get(key)

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = value
            self._save()

    def update(self, values: dict[str, Any]) -> None:
        with self._lock:
            self._data.update(values)
            self._save()

    def _save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
