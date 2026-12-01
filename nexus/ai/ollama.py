from __future__ import annotations

import base64
import json
from typing import Iterator, Optional

import requests

from .base import AIError, Provider


def iter_ollama_lines(lines) -> Iterator[str]:
    for ln in lines:
        if not ln:
            continue
        try:
            d = json.loads(ln)
        except ValueError:
            continue
        if d.get("error"):
            raise AIError(f"Ollama: {d['error']}")
        piece = (d.get("message") or {}).get("content", "")
        if piece:
            yield piece
        if d.get("done"):
            return


class OllamaProvider(Provider):
    name = "ollama"
    is_cloud = False

    def __init__(self, url: str, model: str, vision_model: str = ""):
        self.url = url.rstrip("/")
        self.model, self.vision_model = model, vision_model

    def _err(self, e: Exception) -> AIError:
        if isinstance(e, requests.ConnectionError):
            return AIError("Ollama'ya bağlanılamadı. Ollama kurulu ve çalışıyor mu? (`ollama serve`)")
        if isinstance(e, requests.HTTPError) and e.response is not None and e.response.status_code == 404:
            return AIError(f"'{self.model}' modeli yüklü değil. Terminalde `ollama pull {self.model}` çalıştır.")
        return AIError(f"Ollama hatası: {e}")

    def chat(self, messages, temperature=0.4, cancel=None, model: Optional[str] = None) -> Iterator[str]:
        body = {"model": model or self.model, "messages": messages, "stream": True,
                "options": {"temperature": temperature}, "keep_alive": "10m"}
        try:
            with requests.post(f"{self.url}/api/chat", json=body, stream=True, timeout=(5, 120)) as r:
                r.raise_for_status()
                for piece in iter_ollama_lines(r.iter_lines()):
                    if cancel is not None and cancel.is_set():
                        return
                    yield piece
        except requests.RequestException as e:
            raise self._err(e) from e

    def vision(self, prompt: str, image_jpeg: bytes) -> str:
        if not self.vision_model:
            raise AIError("Ayarlar'dan bir görsel model seç (ör. qwen2.5vl:3b).")
        msg = [{"role": "user", "content": prompt, "images": [base64.b64encode(image_jpeg).decode()]}]
        old = self.model
        try:
            return "".join(self.chat(msg, 0.2, model=self.vision_model))
        finally:
            self.model = old

    def list_models(self) -> list[str]:
        try:
            r = requests.get(f"{self.url}/api/tags", timeout=4)
            r.raise_for_status()
            return sorted(m["name"] for m in r.json().get("models", []))
        except (requests.RequestException, ValueError) as e:
            raise self._err(e) from e
