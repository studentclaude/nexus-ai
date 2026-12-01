from datetime import datetime
from pathlib import Path

from nexus import killswitch
from nexus.actions import execute
from nexus.core.assistant import Assistant
from nexus.core.commands import parse_command
from nexus.timeparse import parse_when


def P(t):
    i = parse_command(t)
    return (i.action, i.params) if i else None


def test_parser_basic():
    assert P("spotify'ı aç") == ("open_app", {"name": "spotify"})
    assert P("hesap makinesini aç")[0] == "open_app"
    assert P("indirilenler klasörünü aç")[0] == "open_folder"
    assert P("masaüstünü aç")[0] == "open_folder"
    assert P("youtube.com aç")[0] == "open_url"
    assert P("cpu kullanımı") == ("system_status", {"what": "cpu"})
    assert P("rapor dosyasını ara")[1]["query"] == "rapor"
    assert P("pdf dosyalarını ara")[1]["ext"] == "pdf"
    assert P("indirilenlerde fatura ara")[0] == "search_files"
    assert P("hava durumu ara")[0] == "web_search"
    assert P("google'da kedi ara")[1]["engine"] == "google"
    assert P("hesapla 12*5+3")[1]["expression"] == "12*5+3"
    assert P("dur")[0] == "_stop"
    assert P("blabla xyz qwe") is None


def test_reminder_parse():
    n = datetime(2026, 12, 1, 10, 0)
    w = parse_when("10 dakika sonra su içmeyi hatırlat", n)
    assert w.due == datetime(2026, 12, 1, 10, 10) and w.remainder == "su içmeyi"
    w = parse_when("yarın saat 15:00te toplantı", n)
    assert w.due == datetime(2026, 12, 2, 15, 0)
    assert parse_when("her sabah 09:00 spor", n).repeat == "daily"
    assert parse_when("akşam 8de ilaç", n).due.hour == 20


def test_calc_and_time(ctx):
    assert execute("calculate", {"expression": "2+3*4"}, ctx).data == 14
    assert not execute("calculate", {"expression": "__import__('os')"}, ctx).ok
    assert execute("get_time", {}, ctx).ok


def test_validation(ctx):
    assert not execute("open_app", {}, ctx).ok
    assert not execute("open_app", {"name": "x", "evil": 1}, ctx).ok
    assert not execute("yok_islem", {}, ctx).ok
    assert not execute("open_url", {"url": "javascript:alert(1)"}, ctx).ok
    assert not execute("open_url", {"url": "file:///etc/passwd"}, ctx).ok


def test_blocked_apps_and_files(ctx, tmp_path, monkeypatch):
    from nexus.actions import apps
    monkeypatch.setattr(apps, "_open_native", lambda t: None)
    assert not execute("open_app", {"name": "powershell"}, ctx).ok
    exe = tmp_path / "x.exe"
    exe.write_text("x")
    assert not execute("open_file", {"path": str(exe)}, ctx).ok
    txt = tmp_path / "a.txt"
    txt.write_text("x")
    assert execute("open_file", {"path": str(txt)}, ctx).ok


def test_search_and_duplicates(ctx):
    home = Path.home()
    (home / "Documents" / "Rapor Şubat.pdf").write_text("a")
    (home / "Downloads" / "x1.bin").write_bytes(b"a" * 3000)
    (home / "Downloads" / "x2.bin").write_bytes(b"a" * 3000)
    (home / "Downloads" / "y.bin").write_bytes(b"b" * 3000)
    r = execute("search_files", {"query": "rapor subat"}, ctx)
    assert r.ok and len(r.data) == 1
    d = execute("find_duplicates", {"folder": "indirilenler"}, ctx)
    assert len(d.data) == 1 and len(d.data[0]) == 2


def test_organize_and_undo(ctx):
    dl = Path.home() / "Downloads"
    (dl / "a.jpg").write_text("1")
    (dl / "b.pdf").write_text("2")
    assert execute("organize_folder", {"folder": "indirilenler"}, ctx).ok
    assert (dl / "Resimler" / "a.jpg").exists() and (dl / "Belgeler" / "b.pdf").exists()
    assert execute("undo_organize", {}, ctx).ok
    assert (dl / "a.jpg").exists() and (dl / "b.pdf").exists()


def test_confirm_denied_blocks(ctx):
    dl = Path.home() / "Downloads"
    (dl / "a.jpg").write_text("1")
    ctx.confirm = lambda req: False
    assert not execute("organize_folder", {"folder": "indirilenler"}, ctx).ok
    assert (dl / "a.jpg").exists()
    ctx.confirm = None
    assert not execute("delete_files", {"paths": [str(dl / "a.jpg")]}, ctx).ok
    assert (dl / "a.jpg").exists()


def test_delete_protected_and_trash(ctx, monkeypatch):
    from nexus.actions import files
    assert files.is_protected(Path.home()) and files.is_protected(Path("/"))
    assert not execute("delete_files", {"paths": [str(Path.home())]}, ctx).ok
    sent = []
    monkeypatch.setattr(files, "trash", lambda ps: sent.extend(map(str, ps)) or sent)
    f = Path.home() / "Downloads" / "z.txt"
    f.write_text("z")
    assert execute("delete_files", {"paths": [str(f)]}, ctx).ok and sent == [str(f)]


def test_killswitch_blocks_risky(ctx):
    dl = Path.home() / "Downloads"
    (dl / "a.jpg").write_text("1")
    killswitch.trip()
    r = execute("organize_folder", {"folder": "indirilenler"}, ctx)
    assert not r.ok and (dl / "a.jpg").exists()
    killswitch.reset()


def test_reminders_workspace_history(ctx):
    assert execute("set_reminder", {"text": "su", "when": "10 dakika sonra"}, ctx).ok
    assert len(ctx.db.list_reminders()) == 1
    assert execute("save_workspace", {"name": "iş", "items": ["app:Spotify", "url:github.com"]}, ctx).ok
    assert not execute("save_workspace", {"name": "x", "items": ["rm -rf /"]}, ctx).ok
    assert execute("delete_workspace", {"name": "yok"}, ctx).ok is False
    assert execute("delete_workspace", {"name": "iş"}, ctx).ok
    assert len(ctx.db.list_history()) >= 3


def test_assistant_flow(ctx):
    a = Assistant(ctx)
    cid = ctx.db.new_conversation("t")
    r = a.handle("saat kaç", cid)
    assert r.ok and "Saat" in r.text
    assert a.handle("dur", cid).action == "_stop" and killswitch.is_tripped()
    a.handle("devam", cid)
    assert not killswitch.is_tripped()
    assert not a.handle("anlamsız cümle burada", cid).ok
    assert len(ctx.db.messages(cid)) == 8


def test_settings_and_secrets(tmp_path):
    from nexus import secrets
    from nexus.settings import Settings
    s = Settings(tmp_path / "x.json")
    s.set("theme", "light")
    assert Settings(tmp_path / "x.json").get("theme") == "light"
    secrets.set_secret("k", "abc")
    assert secrets.get_secret("k") == "abc"
    secrets.delete_secret("k")
    assert secrets.get_secret("k") is None
    assert "abc" not in (tmp_path / "x.json").read_text()
