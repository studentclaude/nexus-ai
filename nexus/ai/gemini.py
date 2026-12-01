from __future__ import annotations

import base64
import json
from typing import Iterator

import requests

from .. import secrets
from .base import AIError, Provider

BASE = "https://generativelanguage.googleapis.com/v1beta"


def iter_gemini_sse(lines) -> Iterator[str]:
    for ln in lines:
        if isinstance(ln, bytes):
            ln = ln.decode("utf-8", "replace")
        if not ln.startswith("data:"):
            continue
        try:
            d = json.loads(ln[5:].strip())
        except ValueError:
            continue
        for cand in d.get("candidates", []):
            for part in (cand.get("content") or {}).get("parts", []):
                if part.get("text"):
                    yield part["text"]


def to_gemini(messages: list[dict]) -> tuple[str, list[dict]]:
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]}
                for m in messages if m["role"] != "system"]
    return system, contents


class GeminiProvider(Provider):
    name = "gemini"
    is_cloud = True

    def __init__(self, model: str):
        self.model = model

    def _headers(self) -> dict:
        key = secrets.get_secret("gemini_api_key")
        if not key:
            raise AIError("Gemini API anahtarı yok. Ayarlar > Yapay zekâ bölümünden ekle.")
        return {"x-goog-api-key": key, "Content-Type": "application/json"}   # anahtar URL'ye yazılmaz

    def _http_err(self, e: Exception) -> AIError:
        if isinstance(e, requests.HTTPError) and e.response is not None:
            c = e.response.status_code
            if c in (400, 403):
                return AIError("Gemini isteği reddetti (API anahtarı geçersiz veya yetkisiz olabilir).")
            if c == 429:
                return AIError("Gemini ücretsiz kullanım sınırına ulaşıldı; biraz bekle veya Ollama'ya geç.")
        if isinstance(e, requests.ConnectionError):
            return AIError("Gemini'ye bağlanılamadı (internet bağlantısını kontrol et).")
        return AIError(f"Gemini hatası: {e}")

    def chat(self, messages, temperature=0.4, cancel=None) -> Iterator[str]:
        system, contents = to_gemini(messages)
        body = {"contents": contents, "generationConfig": {"temperature": temperature}}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        try:
            with requests.post(f"{BASE}/models/{self.model}:streamGenerateContent?alt=sse", headers=self._headers(),
                               json=body, stream=True, timeout=(5, 120)) as r:
                r.raise_for_status()
                for piece in iter_gemini_sse(r.iter_lines()):
                    if cancel is not None and cancel.is_set():
                        return
                    yield piece
        except requests.RequestException as e:
            raise self._http_err(e) from e

    def vision(self, prompt: str, image_jpeg: bytes) -> str:
        body = {"contents": [{"role": "user", "parts": [
            {"text": prompt}, {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(image_jpeg).decode()}}]}]}
        try:
            r = requests.post(f"{BASE}/models/{self.model}:generateContent", headers=self._headers(), json=body, timeout=90)
            r.raise_for_status()
            parts = r.json()["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts)
        except (requests.RequestException, KeyError, IndexError, ValueError) as e:
            raise self._http_err(e) if isinstance(e, requests.RequestException) else AIError("Gemini yanıtı okunamadı.") from e

    def list_models(self) -> list[str]:
        try:
            r = requests.get(f"{BASE}/models", headers=self._headers(), timeout=8)
            r.raise_for_status()
            return sorted(m["name"].split("/", 1)[1] for m in r.json().get("models", [])
                          if "generateContent" in m.get("supportedGenerationMethods", []))
        except requests.RequestException as e:
            raise self._http_err(e) from e
