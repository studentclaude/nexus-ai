"""Tema: koyu / açık palet ve QSS üretimi. Gereksiz animasyon yok."""
from __future__ import annotations

PALETTES = {
    "dark": dict(bg="#101217", side="#171A21", card="#1C2029", card2="#232836", border="#2A2F3C",
                 text="#E8EAF0", muted="#8E94A6", accent="#7760ED", accent_h="#8A77F2", accent_soft="#2A2550",
                 on_accent="#FFFFFF", danger="#E5484D", ok="#3DD68C", warn="#F5A524", input="#151922"),
    "light": dict(bg="#F3F4F8", side="#FFFFFF", card="#FFFFFF", card2="#EEF0F6", border="#E1E4EC",
                  text="#1A1D27", muted="#6B7186", accent="#7760ED", accent_h="#6A53E6", accent_soft="#ECE9FD",
                  on_accent="#FFFFFF", danger="#D63A3F", ok="#1F9D63", warn="#B7791F", input="#FFFFFF"),
}


def palette(name: str) -> dict:
    return PALETTES.get(name, PALETTES["dark"])


def build_qss(name: str) -> str:
    c = palette(name)
    return f"""
* {{ font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif; font-size: 10.5pt; }}
QWidget {{ background: {c['bg']}; color: {c['text']}; }}
QToolTip {{ background: {c['card2']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 4px 6px; }}
#sidebar {{ background: {c['side']}; border-right: 1px solid {c['border']}; }}
#sidebar QWidget {{ background: transparent; }}
#logo {{ font-size: 15pt; font-weight: 700; color: {c['text']}; letter-spacing: 1px; }}
#logoAccent {{ color: {c['accent']}; }}
QPushButton[nav="true"] {{ background: transparent; border: none; border-radius: 8px; padding: 10px 12px;
    text-align: left; color: {c['muted']}; }}
QPushButton[nav="true"]:hover {{ background: {c['card2']}; color: {c['text']}; }}
QPushButton[nav="true"]:checked {{ background: {c['accent_soft']}; color: {c['accent']}; font-weight: 600; }}
QFrame#card, QFrame[card="true"] {{ background: {c['card']}; border: 1px solid {c['border']}; border-radius: 12px; }}
QFrame[card="true"] QLabel, QFrame#card QLabel {{ background: transparent; }}
QLabel[muted="true"] {{ color: {c['muted']}; background: transparent; }}
QLabel[title="true"] {{ font-size: 15pt; font-weight: 600; background: transparent; }}
QLabel[chip="true"] {{ background: {c['card2']}; color: {c['muted']}; border: 1px solid {c['border']};
    border-radius: 10px; padding: 2px 10px; }}
QPushButton {{ background: {c['card2']}; color: {c['text']}; border: 1px solid {c['border']}; border-radius: 8px;
    padding: 7px 14px; }}
QPushButton:hover {{ border-color: {c['accent']}; }}
QPushButton:disabled {{ color: {c['muted']}; }}
QPushButton[primary="true"] {{ background: {c['accent']}; color: {c['on_accent']}; border: none; font-weight: 600; }}
QPushButton[primary="true"]:hover {{ background: {c['accent_h']}; }}
QPushButton[primary="true"]:disabled {{ background: {c['card2']}; color: {c['muted']}; }}
QPushButton[danger="true"] {{ background: transparent; color: {c['danger']}; border: 1px solid {c['danger']}; font-weight: 600; }}
QPushButton[danger="true"]:hover {{ background: {c['danger']}; color: #FFFFFF; }}
QPushButton[ghost="true"] {{ background: transparent; border: none; padding: 6px; }}
QPushButton[ghost="true"]:hover {{ background: {c['card2']}; }}
QPushButton[chipbtn="true"] {{ background: {c['card']}; border: 1px solid {c['border']}; border-radius: 14px; padding: 6px 14px; color: {c['text']}; }}
QPushButton[chipbtn="true"]:hover {{ border-color: {c['accent']}; color: {c['accent']}; }}
QLineEdit, QPlainTextEdit, QTextEdit, QComboBox, QSpinBox, QKeySequenceEdit {{ background: {c['input']}; border: 1px solid {c['border']};
    border-radius: 8px; padding: 7px 10px; selection-background-color: {c['accent']}; selection-color: #FFFFFF; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QComboBox:focus {{ border-color: {c['accent']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {c['card']}; border: 1px solid {c['border']}; selection-background-color: {c['accent_soft']}; selection-color: {c['text']}; }}
QCheckBox {{ background: transparent; spacing: 8px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 5px; border: 1px solid {c['border']}; background: {c['input']}; }}
QCheckBox::indicator:checked {{ background: {c['accent']}; border-color: {c['accent']}; }}
QProgressBar {{ background: {c['card2']}; border: none; border-radius: 3px; max-height: 6px; min-height: 6px; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 3px; }}
QProgressBar[level="warn"]::chunk {{ background: {c['warn']}; }}
QProgressBar[level="high"]::chunk {{ background: {c['danger']}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 5px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {c['muted']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ height: 10px; background: transparent; }}
QScrollBar::handle:horizontal {{ background: {c['border']}; border-radius: 5px; }}
QTableWidget, QListWidget {{ background: {c['card']}; border: 1px solid {c['border']}; border-radius: 10px; gridline-color: {c['border']}; outline: none; }}
QTableWidget::item, QListWidget::item {{ padding: 6px; }}
QTableWidget::item:selected, QListWidget::item:selected {{ background: {c['accent_soft']}; color: {c['text']}; }}
QHeaderView::section {{ background: {c['card2']}; color: {c['muted']}; border: none; padding: 6px; font-weight: 600; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; color: {c['muted']}; padding: 8px 16px; border-bottom: 2px solid transparent; }}
QTabBar::tab:selected {{ color: {c['accent']}; border-bottom: 2px solid {c['accent']}; }}
QDialog {{ background: {c['bg']}; }}
QMenu {{ background: {c['card']}; border: 1px solid {c['border']}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {c['accent_soft']}; }}
#bubbleUser {{ background: {c['accent']}; border-radius: 14px; }}
#bubbleUser QLabel {{ color: {c['on_accent']}; background: transparent; }}
#bubbleAi {{ background: {c['card']}; border: 1px solid {c['border']}; border-radius: 14px; }}
#bubbleAi QLabel {{ background: transparent; }}
#bubbleSys {{ background: transparent; }}
#bubbleSys QLabel {{ color: {c['muted']}; font-size: 9.5pt; }}
"""
