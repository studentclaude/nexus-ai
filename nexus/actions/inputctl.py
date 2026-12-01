"""Fare/klavye kontrolü ve ekrandaki uygulama öğeleriyle etkileşim. Hepsi onay ister; acil durdurma ile kesilir.
Windows dışında test edilemez (pyautogui/pywinauto gerçek masaüstü gerektirir)."""
from __future__ import annotations

from .. import killswitch
from .registry import CONFIRM, ActionResult, Param, action

BLOCKED_COMBOS = [{"win", "r"}, {"win", "x"}, {"ctrl", "alt", "delete"}, {"ctrl", "alt", "del"}]
ALIASES = {"windows": "win", "control": "ctrl", "return": "enter", "esc": "escape", "sayfa asagi": "pagedown"}


def norm_keys(keys) -> list[str]:
    if isinstance(keys, str):
        keys = [k for k in keys.lower().replace(" ", "").split("+") if k]
    out = [ALIASES.get(k.lower(), k.lower()) for k in keys]
    if not out or len(out) > 4:
        raise ValueError("1-4 tuş belirt")
    s = set(out)
    if any(b <= s for b in BLOCKED_COMBOS):
        raise ValueError("bu tuş kombinasyonu güvenlik nedeniyle engellendi")
    return out


def _gui():
    import pyautogui
    pyautogui.FAILSAFE = True      # fareyi sol üst köşeye çekmek durdurur
    pyautogui.PAUSE = 0.05
    return pyautogui


def send_keys(keys) -> None:
    keys = norm_keys(keys)
    killswitch.check()
    g = _gui()
    g.hotkey(*keys) if len(keys) > 1 else g.press(keys[0])


@action("press_keys", "Tuşa bas", "Tuş veya kısayol gönderir (ör. ctrl+c, enter). win+r gibi kombinasyonlar engelli.",
        [Param("keys", "str")], risk=CONFIRM, input_control=True)
def press_keys(ctx, keys):
    try:
        send_keys(keys)
    except ValueError as e:
        return ActionResult(False, str(e))
    return ActionResult(True, f"Tuşa basıldı: {keys}")


@action("type_text", "Metin yaz", "Etkin pencereye metin yazar (en fazla 500 karakter).",
        [Param("text", "str")], risk=CONFIRM, input_control=True,
        describe=lambda p: ["Etkin pencereye şu metin yazılacak:", p["text"][:500]])
def type_text(ctx, text):
    if len(text) > 500:
        return ActionResult(False, "Metin 500 karakteri aşıyor.")
    g = _gui()
    for i in range(0, len(text), 20):          # parça parça: acil durdurma araya girebilir
        killswitch.check()
        g.write(text[i:i + 20], interval=0.01)
    return ActionResult(True, "Metin yazıldı.")


def _check_xy(x, y):
    g = _gui()
    w, h = g.size()
    if not (0 <= x < w and 0 <= y < h):
        raise ValueError(f"Koordinat ekran dışında (ekran {w}x{h}).")
    return g


@action("mouse_move", "Fareyi taşı", "Fareyi ekran koordinatına taşır.",
        [Param("x", "int"), Param("y", "int")], risk=CONFIRM, input_control=True)
def mouse_move(ctx, x, y):
    try:
        _check_xy(x, y).moveTo(x, y, duration=0.2)
    except ValueError as e:
        return ActionResult(False, str(e))
    return ActionResult(True, f"Fare ({x}, {y}) konumuna taşındı.")


@action("mouse_click", "Fare tıklaması", "Ekran koordinatına tıklar.",
        [Param("x", "int"), Param("y", "int"), Param("button", "str", False, "left", choices=("left", "right"))],
        risk=CONFIRM, input_control=True)
def mouse_click(ctx, x, y, button="left"):
    try:
        _check_xy(x, y).click(x, y, button=button)
    except ValueError as e:
        return ActionResult(False, str(e))
    return ActionResult(True, f"({x}, {y}) konumuna tıklandı.")


def _uia_window():
    from pywinauto import Desktop
    return Desktop(backend="uia").window(active_only=True)


@action("list_ui_elements", "Pencere öğelerini listele", "Etkin pencerenin tıklanabilir öğelerini (buton, bağlantı...) listeler. Yalnızca Windows.", [])
def list_ui_elements(ctx):
    try:
        win = _uia_window()
        names = []
        for c in win.descendants(control_type=None)[:400]:
            if c.element_info.control_type in ("Button", "MenuItem", "Hyperlink", "TabItem", "CheckBox", "ListItem"):
                n = c.window_text().strip()
                if n and n not in names:
                    names.append(n)
    except ImportError:
        return ActionResult(False, "Bu özellik Windows'ta pywinauto gerektirir.")
    except Exception as e:
        return ActionResult(False, f"Pencere öğeleri okunamadı: {e}")
    return ActionResult(True, "**Etkin penceredeki öğeler:**\n\n" + "\n".join(f"- {n}" for n in names[:40]) if names else "Öğe bulunamadı.", names)


@action("click_ui_element", "Pencere öğesine tıkla", "Etkin penceredeki adı verilen butona/öğeye tıklar. Yalnızca Windows.",
        [Param("name", "str")], risk=CONFIRM, input_control=True)
def click_ui_element(ctx, name):
    try:
        win = _uia_window()
        killswitch.check()
        for c in win.descendants():
            if c.window_text().strip().lower() == name.strip().lower() and c.element_info.control_type in (
                    "Button", "MenuItem", "Hyperlink", "TabItem", "CheckBox", "ListItem"):
                c.invoke() if hasattr(c, "invoke") else c.click_input()
                return ActionResult(True, f"“{name}” öğesine tıklandı.")
    except ImportError:
        return ActionResult(False, "Bu özellik Windows'ta pywinauto gerektirir.")
    except killswitch.Aborted:
        raise
    except Exception as e:
        return ActionResult(False, f"Tıklanamadı: {e}")
    return ActionResult(False, f"“{name}” adlı öğe bulunamadı.")
