"""Güvenlik odaklı testler: enjeksiyon, sızıntı, onay atlatma, yol koruması."""
import json
from pathlib import Path

from nexus import killswitch, secrets
from nexus.actions import all_actions, execute
from nexus.ai.manager import AIManager
from nexus.core.ai_router import AIHandler


class Fake:
    name, is_cloud = "fake", False

    def __init__(self, t):
        self.t = t

    def chat(self, m, temperature=0.4, cancel=None):
        yield self.t


def handler(ctx, text):
    ctx.settings.set("provider", "ollama")
    ctx.ai = AIManager(ctx.settings)
    ctx.ai.provider = lambda: Fake(text)
    return AIHandler(ctx, ctx.ai)


def test_no_shell_action_exists():
    names = {a.name for a in all_actions()}
    assert not names & {"run_shell", "shell", "exec", "run_command", "powershell", "cmd"}


def test_ai_risky_action_needs_confirm(ctx):
    f = Path.home() / "Downloads" / "k.txt"
    f.write_text("x")
    asked = []
    ctx.confirm = lambda r: asked.append(r.action) or False
    h = handler(ctx, json.dumps({"action": "delete_files", "params": {"paths": [str(f)]}}).join(["ACTION: ", ""]))
    assert not h("sil", None, None).ok and asked == ["delete_files"] and f.exists()


def test_ai_cannot_smuggle_extra_params(ctx):
    h = handler(ctx, 'ACTION: {"action":"open_url","params":{"url":"example.com","cmd":"calc"}}')
    assert not h("x", None, None).ok


def test_no_confirm_callback_denies(ctx):
    ctx.confirm = None
    assert not execute("save_workspace", {"name": "a", "items": ["app:x"]}, ctx).ok
    assert ctx.db.list_workspaces() == []


def test_confirm_all_setting(ctx):
    ctx.settings.set("confirm_all", True)
    asked = []
    ctx.confirm = lambda r: asked.append(1) or False
    assert not execute("get_time", {}, ctx).ok and asked


def test_input_blocked_after_estop(ctx):
    killswitch.trip()
    r = execute("press_keys", {"keys": "ctrl+c"}, ctx)
    assert not r.ok
    killswitch.reset()


def test_key_never_in_settings_or_history(ctx, tmp_path):
    secrets.set_secret("gemini_api_key", "SECRET-KEY-123")
    ctx.settings.set("provider", "gemini")
    execute("get_time", {}, ctx)
    blob = (tmp_path / "s.json").read_text() + json.dumps(ctx.db.list_history())
    assert "SECRET-KEY-123" not in blob
    secrets.delete_secret("gemini_api_key")


def test_open_url_schemes(ctx):
    for bad in ("javascript:alert(1)", "file:///C:/Windows/win.ini", "ftp://x.com", "data:text/html,x"):
        assert not execute("open_url", {"url": bad}, ctx).ok


def test_link_handler_only_nexus_open(qtbot, ctx):
    from nexus.state import AppState
    from nexus.ui.pages_chat import ChatPage
    from nexus.ui.workers import StatusPoller
    page = ChatPage(AppState(settings=ctx.settings, db=ctx.db), StatusPoller())
    qtbot.addWidget(page)
    page.on_link("https://evil.example/x")
    page.on_link("file:///etc/passwd")
    assert ctx.db.list_history() == []


def test_ai_safe_action_also_needs_confirm(ctx):
    asked = []
    ctx.confirm = lambda r: asked.append(r.action) or False
    h = handler(ctx, 'ACTION: {"action":"get_time","params":{}}')
    assert not h("x", None, None).ok and asked == ["get_time"]
    ctx.settings.set("ai_confirm_all", False)
    assert handler(ctx, 'ACTION: {"action":"get_time","params":{}}')("x", None, None).ok
