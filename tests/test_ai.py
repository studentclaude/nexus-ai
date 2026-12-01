import json

from nexus.ai.gemini import iter_gemini_sse, to_gemini
from nexus.ai.ollama import iter_ollama_lines
from nexus.core.ai_router import AIHandler, parse_action, stream_with_action
from nexus.ai.manager import AIManager


class Fake:
    name, is_cloud = "fake", False

    def __init__(self, text):
        self.text = text

    def chat(self, msgs, temperature=0.4, cancel=None):
        self.msgs = msgs
        for i in range(0, len(self.text), 5):
            yield self.text[i:i + 5]


def make(ctx, monkeypatch, text):
    ctx.settings.set("provider", "ollama")
    ctx.ai = AIManager(ctx.settings)
    fake = Fake(text)
    monkeypatch.setattr(ctx.ai, "provider", lambda: fake)
    return AIHandler(ctx, ctx.ai), fake


def test_stream_parsers():
    ol = [json.dumps({"message": {"content": "Mer"}}), json.dumps({"message": {"content": "haba"}, "done": True})]
    assert "".join(iter_ollama_lines(ol)) == "Merhaba"
    sse = ['data: ' + json.dumps({"candidates": [{"content": {"parts": [{"text": "Hi"}]}}]}), ""]
    assert list(iter_gemini_sse(sse)) == ["Hi"]
    sysm, c = to_gemini([{"role": "system", "content": "s"}, {"role": "assistant", "content": "a"}])
    assert sysm == "s" and c[0]["role"] == "model"


def test_stream_detect():
    out = []
    assert stream_with_action(iter(["Tam", "am"]), out.append)[0] == "text" and "".join(out) == "Tamam"
    out.clear()
    mode, full = stream_with_action(iter(['  ACT', 'ION: {"action":"get_time"}']), out.append)
    assert mode == "action" and not out
    assert parse_action(full) == [{"action": "get_time", "params": {}}]


def test_ai_chat_and_action(ctx, monkeypatch):
    h, fake = make(ctx, monkeypatch, "Merhaba! Nasıl yardımcı olabilirim?")
    toks = []
    r = h("selam", None, toks.append)
    assert r.ok and "".join(toks).startswith("Merhaba")
    h, _ = make(ctx, monkeypatch, 'ACTION: {"action":"get_time","params":{}}')
    assert "Saat" in h("saati söyle", None, None).text


def test_ai_cannot_bypass_validation(ctx, monkeypatch):
    h, _ = make(ctx, monkeypatch, 'ACTION: {"action":"run_shell","params":{"cmd":"del /s *"}}')
    assert not h("x", None, None).ok
    h, _ = make(ctx, monkeypatch, 'ACTION: {"action":"delete_files","params":{"paths":["/etc"]}}')
    ctx.confirm = lambda req: True
    assert not h("x", None, None).ok          # korumalı yol
    h, _ = make(ctx, monkeypatch, "ACTION: not json")
    assert not h("x", None, None).ok


def test_ai_disabled_returns_none(ctx):
    ctx.ai = AIManager(ctx.settings)
    assert AIHandler(ctx, ctx.ai)("x", None, None) is None
