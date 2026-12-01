from __future__ import annotations

import threading
from typing import Iterator, Optional


class AIError(Exception):
    """Kullanıcıya gösterilebilir AI hatası."""


class Provider:
    name = "base"
    is_cloud = False

    def chat(self, messages: list[dict], temperature: float = 0.4,
             cancel: Optional[threading.Event] = None) -> Iterator[str]:
        raise NotImplementedError

    def vision(self, prompt: str, image_jpeg: bytes) -> str:
        raise AIError("Bu sağlayıcı görsel analizi desteklemiyor.")

    def list_models(self) -> list[str]:
        return []
