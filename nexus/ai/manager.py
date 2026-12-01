from __future__ import annotations

from typing import Optional

from .base import AIError, Provider
from .gemini import GeminiProvider
from .ollama import OllamaProvider


class AIManager:
    """Ayarlardan canlı olarak sağlayıcı üretir; ayar değişimi anında geçerli olur."""

    def __init__(self, settings):
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return self.settings.get("provider") in ("ollama", "gemini")

    @property
    def is_cloud(self) -> bool:
        return self.settings.get("provider") == "gemini"

    def provider(self) -> Optional[Provider]:
        s = self.settings
        p = s.get("provider")
        if p == "ollama":
            return OllamaProvider(s.get("ollama_url"), s.get("ollama_model"), s.get("ollama_vision_model"))
        if p == "gemini":
            return GeminiProvider(s.get("gemini_model"))
        return None

    def require(self) -> Provider:
        p = self.provider()
        if p is None:
            raise AIError("AI sağlayıcısı kapalı. Ayarlar > Yapay zekâ bölümünden Ollama veya Gemini seç.")
        return p
