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
