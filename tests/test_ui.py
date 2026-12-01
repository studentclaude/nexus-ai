import pytest

pytest.importorskip("PySide6")


def test_window_and_chat(qtbot, ctx):
    from nexus.state import AppState
    from nexus.ui.main_window import MainWindow
    st = AppState(settings=ctx.settings, db=ctx.db)
    w = MainWindow(st)
    qtbot.addWidget(w)
    w.show()
    w.chat.send("saat kaç")
    qtbot.waitUntil(lambda: not w.chat.busy, timeout=5000)
    assert "Saat" in w.chat.chat._bubbles[-1].label.text()
    for i in range(len(w.pages)):
        w.goto(i)
    w.apply_theme("light")
    w.apply_theme("dark")
    assert st.ctx.confirm is not None


def test_phase3_pages(qtbot, ctx):
    import time
    from nexus.state import AppState
    from nexus.ui.main_window import MainWindow
    ctx.db.add_reminder(time.time() - 5, "su iç")
    ctx.db.save_automation("t", [{"action": "get_time", "params": {}}], "")
    st = AppState(settings=ctx.settings, db=ctx.db)
    w = MainWindow(st)
    qtbot.addWidget(w)
    w.show()
    w.tick()
    assert any("su iç" in b.label.text() for b in w.chat.chat._bubbles)
    w.goto(2)
    w.auto.refresh()
    assert w.auto.table.rowCount() == 1
    got = []
    w.auto.posted.connect(got.append)
    w.auto.start("t", ctx.db.get_automation("t")["steps"])
    qtbot.waitUntil(lambda: bool(got), timeout=5000)
    w.goto(3)
    w.reminders.text.setText("x")
    w.reminders.when.setText("5 dakika sonra")
    w.reminders._add()
    assert w.reminders.table.rowCount() == 1
    from nexus.ui.pages_auto import AutomationDialog, StepDialog
    d = StepDialog(w)
    d.combo.setCurrentIndex(d.combo.findData("open_app"))
    d.fields["name"].setText("Spotify")
    d._ok()
    assert d.result_step == {"action": "open_app", "params": {"name": "Spotify"}}
