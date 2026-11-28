"""
Roblox Multi Manager
1. Pick how many Roblox windows you want.   2. Paste the game link.
3. Log each window in with a different account.   4. Join all.
Every Roblox runs live inside one page; expand one to play it big.
Auto-rejoin on crash / disconnect / freeze, plus live PC performance stats.

Run:  python roblox_manager.py      (needs: pip install PySide6 requests psutil)
"""
import json
import math
import re
import sys
import threading
import time

import psutil
import requests
from PySide6.QtCore import QBuffer, QIODevice, QObject, QRectF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (QAction, QBrush, QColor, QFont, QIcon, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPalette, QPen, QPixmap)
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (QAbstractButton, QApplication, QDialog, QFrame, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QProgressBar, QPushButton,
                               QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from extras import (APP_DIR, DEFAULT_SETTINGS, anti_afk_pulse, apply_roblox_settings, create_desktop_shortcut,
                    idle_seconds, level, pc_risk, restore_roblox_settings, roblox_risk, set_app_id, set_priority,
                    write_ico)

from core import (DATA_FILE, DISCONNECT_GRACE, GB, GWL_STYLE, HANG_LIMIT, LOG_DIR, RESTART_DELAY,
                  SWP_ASYNC, SWP_FRAMECHANGED, SWP_NOACTIVATE, SWP_NOZORDER, SWP_SHOWWINDOW, WS_CHILD,
                  WS_FRAME_BITS, WS_POPUP, WS_VISIBLE, DC_PATTERNS, OK_PATTERNS, GpuCounters, Launcher,
                  Slot, find_window, get_user, hold_singleton_mutex, is_roblox, kill, parse_target, protect,
                  roblox_pids, user32)
import ctypes
from ctypes import wintypes

# =========================================================================== look

BG, SIDEBAR, CARD, CARD_HI = "#0b0c10", "#101117", "#15171f", "#1b1e29"
BORDER, BORDER_HI = "#222633", "#2a2f40"
LINE = "#232736"
TEXT, MUTED, DIM = "#eceef6", "#8a8fa6", "#5d6278"
ACCENT, ACCENT2 = "#5b7cfa", "#a55bff"
GREEN, YELLOW, ORANGE, RED = "#3ddc97", "#f5b84a", "#ff9354", "#ff5d6c"
ICON_FONT = '"Segoe Fluent Icons", "Segoe MDL2 Assets"'
G = dict(play="", refresh="", expand="", shrink="", stop="", more="",
         add="", minus="", link="", user="", pop="", trash="",
         grid="", bolt="", people="", game="", settings="")

QSS = f"""
* {{ font-family: "Segoe UI Variable Text", "Segoe UI"; font-size: 13px; color: {TEXT}; }}
QMainWindow, #central {{ background: {BG}; }}
#sidebar {{ background: {SIDEBAR}; border-right: 1px solid {LINE}; }}
#sidebar QScrollArea, #sidebar #sideInner {{ background: transparent; border: none; }}
#card {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 14px; }}
#cardTitle {{ color: {DIM}; font-size: 11px; font-weight: 600; letter-spacing: 1.2px; }}
#brand {{ font-size: 16px; font-weight: 700; }}
#brandSub {{ color: {MUTED}; font-size: 11px; }}
#h1 {{ font-family: "Segoe UI Variable Display", "Segoe UI"; font-size: 24px; font-weight: 700; }}
#muted {{ color: {MUTED}; }}
#dim {{ color: {DIM}; font-size: 12px; }}
#big {{ font-size: 22px; font-weight: 700; }}
#gameName {{ font-size: 14px; font-weight: 600; }}

QLineEdit {{ background: {BG}; border: 1px solid {LINE}; border-radius: 10px; padding: 9px 11px;
             selection-background-color: {ACCENT}; }}
QLineEdit:focus {{ border: 1px solid {ACCENT}; }}
QSpinBox {{ background: {BG}; border: 1px solid {LINE}; border-radius: 8px; padding: 6px 8px; }}
QSpinBox:focus {{ border: 1px solid {ACCENT}; }}
QDialog {{ background: {BG}; }}
QScrollArea {{ background: transparent; }}

QPushButton {{ background: {CARD_HI}; border: 1px solid {LINE}; border-radius: 10px; padding: 8px 14px;
               font-weight: 600; }}
QPushButton:hover {{ background: #232737; border-color: {BORDER_HI}; }}
QPushButton:pressed {{ background: #1a1d29; }}
QPushButton:disabled {{ color: {DIM}; background: {CARD}; }}
QPushButton#primary {{ border: none; color: white; padding: 11px 14px; font-size: 14px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {ACCENT}, stop:1 {ACCENT2}); }}
QPushButton#primary:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #6f8dff, stop:1 #b672ff); }}
QPushButton#primary:disabled {{ background: #2a2d3d; color: {DIM}; }}
QPushButton#ghostDanger {{ background: transparent; color: {RED}; border: 1px solid #3a2530; }}
QPushButton#ghostDanger:hover {{ background: #2a1820; }}
QPushButton#icon {{ font-family: {ICON_FONT}; font-size: 13px; background: transparent; border: none;
    border-radius: 8px; padding: 0; color: {MUTED}; min-width: 30px; max-width: 30px; min-height: 30px; max-height: 30px; }}
QPushButton#icon:hover {{ background: rgba(255,255,255,20); color: {TEXT}; }}
QPushButton#icon[danger="true"]:hover {{ background: rgba(255,93,108,34); color: {RED}; }}
QPushButton#icon[accent="true"] {{ color: {ACCENT}; }}
QPushButton#stepBtn {{ font-family: {ICON_FONT}; font-size: 11px; padding: 0; border-radius: 9px;
    min-width: 34px; max-width: 34px; min-height: 34px; max-height: 34px; }}

#tile {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 16px; }}
#tile:hover {{ border: 1px solid {BORDER_HI}; }}
#tile[active="true"] {{ border: 1px solid {ACCENT}; }}
#tileName {{ font-size: 14px; font-weight: 650; }}
#chip {{ color: {MUTED}; font-size: 12px; background: rgba(255,255,255,8); border-radius: 8px; padding: 3px 8px; }}

QMenu {{ background: {CARD_HI}; border: 1px solid {BORDER_HI}; border-radius: 12px; padding: 6px; }}
QMenu::item {{ padding: 8px 26px 8px 14px; border-radius: 8px; }}
QMenu::item:selected {{ background: rgba(255,255,255,18); }}
QMenu::separator {{ height: 1px; background: {LINE}; margin: 5px 8px; }}
QMenu::indicator {{ width: 14px; height: 14px; left: 6px; }}

QProgressBar {{ background: rgba(255,255,255,13); border: none; border-radius: 4px; max-height: 8px; min-height: 8px; }}
QProgressBar::chunk {{ border-radius: 4px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {ACCENT}, stop:1 {ACCENT2}); }}

QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: rgba(255,255,255,28); border-radius: 3px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}
QToolTip {{ background: {CARD_HI}; color: {TEXT}; border: 1px solid {BORDER_HI}; border-radius: 6px; padding: 5px 8px; }}
QMessageBox {{ background: {CARD}; }}
"""


def status_color(s):
    if s == "In game":
        return GREEN
    if s in ("Queued", "Launching", "Loading"):
        return YELLOW
    if s.startswith("Error"):
        return RED
    if s == "Offline":
        return DIM
    return ORANGE


def rgba(hex_, a):
    c = QColor(hex_)
    return f"rgba({c.red()},{c.green()},{c.blue()},{a})"


def short_num(n):
    for div, suf in ((1e6, "M"), (1e3, "K")):
        if n >= div:
            return f"{n / div:.1f}".rstrip("0").rstrip(".") + suf
    return str(n)


def shaped_pixmap(src, size, radius=None, letter="?"):
    """Circle (radius=None) or rounded-square image; gradient + letter if no image."""
    dpr = 2
    out = QPixmap(size * dpr, size * dpr)
    out.setDevicePixelRatio(dpr)
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    path = QPainterPath()
    if radius is None:
        path.addEllipse(0, 0, size, size)
    else:
        path.addRoundedRect(0, 0, size, size, radius, radius)
    p.setClipPath(path)
    if src is not None and not src.isNull():
        s = src.scaled(size * dpr, size * dpr, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                       Qt.TransformationMode.SmoothTransformation)
        p.drawPixmap(QRectF(0, 0, size, size), s, QRectF(0, 0, s.width(), s.height()))
    else:
        g = QLinearGradient(0, 0, size, size)
        g.setColorAt(0, QColor(ACCENT))
        g.setColorAt(1, QColor(ACCENT2))
        p.fillRect(0, 0, size, size, g)
        p.setPen(QColor("white"))
        f = QFont("Segoe UI", max(6, int(size * 0.36)))
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, letter.upper())
    p.end()
    return out


def style_titlebar(widget):
    """Dark Windows 11 title bar that matches the app."""
    try:
        hwnd = wintypes.HWND(int(widget.winId()))
        dwm = ctypes.windll.dwmapi
        for attr, val in ((20, 1), (35, 0x00100C0B), (34, 0x00362723)):  # dark mode, caption color, border
            v = ctypes.c_int(val)
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(v), 4)
    except Exception:
        pass


gdi32 = ctypes.windll.gdi32
gdi32.CreateRoundRectRgn.restype = wintypes.HANDLE
user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HANDLE, wintypes.BOOL]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetForegroundWindow.restype = wintypes.HWND
GWL_EXSTYLE, GWLP_HWNDPARENT, WS_EX_APPWINDOW = -20, -8, 0x00040000

# =========================================================================== web lookups (background)


def fetch_game(place_id):
    u = requests.get(f"https://apis.roblox.com/universes/v1/places/{place_id}/universe", timeout=10).json()["universeId"]
    g = requests.get(f"https://games.roblox.com/v1/games?universeIds={u}", timeout=10).json()["data"][0]
    img = None
    try:
        icon = requests.get(f"https://thumbnails.roblox.com/v1/games/icons?universeIds={u}&returnPolicy=PlaceHolder"
                            f"&size=150x150&format=Png&isCircular=false", timeout=10).json()["data"][0]["imageUrl"]
        img = requests.get(icon, timeout=10).content
    except Exception:
        pass
    return {"name": g["name"], "creator": g["creator"]["name"], "playing": g.get("playing", 0), "img": img}


def fetch_avatar(user_id):
    url = requests.get(f"https://thumbnails.roblox.com/v1/users/avatar-headshot?userIds={user_id}"
                       f"&size=150x150&format=Png&isCircular=false", timeout=10).json()["data"][0]["imageUrl"]
    return requests.get(url, timeout=10).content


def fetch_account_age(user_id):
    from datetime import datetime, timezone
    created = requests.get(f"https://users.roblox.com/v1/users/{user_id}", timeout=10).json()["created"]
    dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
    return (datetime.now(timezone.utc) - dt).days

# =========================================================================== app icon


def render_logo(size):
    """App icon: purple-blue tile with two stacked game windows and a play button."""
    img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = float(size)
    g = QLinearGradient(0, 0, s, s)
    g.setColorAt(0, QColor(ACCENT))
    g.setColorAt(1, QColor(ACCENT2))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(QRectF(0, 0, s, s), s * 0.23, s * 0.23)
    shine = QLinearGradient(0, 0, 0, s * 0.6)
    shine.setColorAt(0, QColor(255, 255, 255, 50))
    shine.setColorAt(1, QColor(255, 255, 255, 0))
    p.setBrush(shine)
    p.drawRoundedRect(QRectF(0, 0, s, s), s * 0.23, s * 0.23)
    r = s * 0.07
    p.setBrush(QColor(255, 255, 255, 120))
    p.drawRoundedRect(QRectF(s * 0.32, s * 0.19, s * 0.48, s * 0.38), r, r)      # back window
    p.setBrush(QColor(255, 255, 255, 250))
    p.drawRoundedRect(QRectF(s * 0.18, s * 0.38, s * 0.52, s * 0.42), r, r)      # front window
    cx, cy, t = s * 0.44, s * 0.59, s * 0.11
    tri = QPainterPath()
    tri.moveTo(cx - t * 0.7, cy - t)
    tri.lineTo(cx + t, cy)
    tri.lineTo(cx - t * 0.7, cy + t)
    tri.closeSubpath()
    p.setBrush(QColor(ACCENT2))
    p.drawPath(tri)
    p.end()
    return img


def ensure_icon():
    path = APP_DIR / "app.ico"
    if not path.exists():
        pngs = []
        for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
            buf = QBuffer()
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            render_logo(size).save(buf, "PNG")
            pngs.append((size, bytes(buf.data())))
        write_ico(path, pngs)
    return path

# =========================================================================== settings window


class Switch(QAbstractButton):
    def __init__(self, checked=False):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        if self.isChecked():
            g = QLinearGradient(0, 0, self.width(), 0)
            g.setColorAt(0, QColor(ACCENT))
            g.setColorAt(1, QColor(ACCENT2))
            p.setBrush(g)
        else:
            p.setBrush(QColor("#2a2d3d"))
        p.drawRoundedRect(QRectF(0, 0, 46, 26), 13, 13)
        p.setBrush(QColor("white"))
        x = 23 if self.isChecked() else 3
        p.drawEllipse(QRectF(x, 3, 20, 20))


class SettingsDialog(QDialog):
    def __init__(self, parent, settings):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.resize(600, 780)
        self.s = settings
        self.inputs = {}
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(22, 20, 22, 10)
        lay.setSpacing(14)
        scroll.setWidget(inner)
        root.addWidget(scroll, 1)
        lay.addWidget(label("Settings", "h1"))

        c, cl = card("Performance")
        self._switch(cl, "low_graphics", "Low graphics", "Lowest quality in every window. Big FPS and RAM saving.")
        self._switch(cl, "mute", "Mute Roblox", "No sound from the windows.")
        self._spin(cl, "fps_cap", "FPS limit", "0 = Roblox default. 30 is plenty for AFK windows and keeps the PC cool.",
                   0, 240, " fps")
        self._switch(cl, "bg_priority", "Lower priority for background windows",
                     "The window you're playing stays smooth; the others get less CPU.")
        hint = label("Graphics, FPS and volume are shared by every Roblox window (and your normal Roblox). "
                     "They're applied each time a window launches.", "dim")
        hint.setWordWrap(True)
        cl.addWidget(hint)
        lay.addWidget(c)

        c, cl = card("Automation")
        self._switch(cl, "anti_afk", "Anti-AFK",
                     "Every few minutes, while you're not touching the PC, each idle window jumps once "
                     "so Roblox doesn't kick it after 20 minutes. Raises the risk score.")
        self._spin(cl, "afk_minutes", "Anti-AFK every", "", 5, 19, " min")
        self._switch(cl, "auto_join", "Join all when the manager opens", "")
        self._spin(cl, "launch_delay", "Delay between launches", "Slower = lighter on your PC and less suspicious.",
                   3, 60, " s")
        lay.addWidget(c)

        c, cl = card("PC protection")
        self._switch(cl, "guard", "Protect my PC", "New windows wait until there is enough free RAM.")
        self._spin(cl, "guard_ram", "Hold new windows when RAM is at", "", 70, 97, " %")
        self._switch(cl, "guard_kill", "Emergency close",
                     "If RAM stays critical for 15 s, close the newest window you're not playing.")
        lay.addWidget(c)

        c, cl = card("Other")
        self._switch(cl, "hotkeys", "Global hotkeys",
                     "Ctrl+Alt+1…9 jumps to that window, Ctrl+Alt+G goes back to the grid. Works while playing.")
        self._switch(cl, "restore_on_exit", "Restore my normal Roblox settings",
                     "Put your own graphics / volume / FPS back when the manager closes.")
        row = QHBoxLayout()
        txt = QVBoxLayout()
        txt.setSpacing(2)
        txt.addWidget(label("Desktop shortcut", "gameName"))
        txt.addWidget(label("Adds (or repairs) the icon on your desktop.", "dim"))
        row.addLayout(txt, 1)
        b = QPushButton("Create shortcut")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(self._shortcut)
        row.addWidget(b)
        cl.addLayout(row)
        lay.addWidget(c)
        lay.addStretch()

        bar = QHBoxLayout()
        bar.setContentsMargins(22, 10, 22, 18)
        bar.addStretch()
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Save")
        save.setObjectName("primary")
        save.setMinimumWidth(120)
        save.clicked.connect(self.accept)
        bar.addWidget(cancel)
        bar.addWidget(save)
        root.addLayout(bar)

    def _row(self, cl, title, desc, widget):
        row = QHBoxLayout()
        row.setSpacing(14)
        txt = QVBoxLayout()
        txt.setSpacing(2)
        txt.addWidget(label(title, "gameName"))
        if desc:
            d = label(desc, "dim")
            d.setWordWrap(True)
            txt.addWidget(d)
        row.addLayout(txt, 1)
        row.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        cl.addLayout(row)

    def _switch(self, cl, key, title, desc):
        w = Switch(bool(self.s[key]))
        self.inputs[key] = w
        self._row(cl, title, desc, w)

    def _spin(self, cl, key, title, desc, lo, hi, suffix):
        w = QSpinBox()
        w.setRange(lo, hi)
        w.setValue(int(self.s[key]))
        w.setSuffix(suffix)
        if key == "fps_cap":
            w.setSpecialValueText("Roblox default")
        w.setMinimumWidth(130)
        self.inputs[key] = w
        self._row(cl, title, desc, w)

    def values(self):
        return {k: (w.isChecked() if isinstance(w, Switch) else w.value()) for k, w in self.inputs.items()}

    def _shortcut(self):
        try:
            lnk = create_desktop_shortcut(ensure_icon())
            QMessageBox.information(self, "Desktop shortcut", f"Shortcut created:\n{lnk}")
        except Exception as e:
            QMessageBox.warning(self, "Desktop shortcut", f"Couldn't create it: {e}")

    def showEvent(self, e):
        super().showEvent(e)
        style_titlebar(self)


class Fetcher(QObject):
    done = Signal(str, object)

    def get(self, key, fn, *args):
        def run():
            try:
                res = fn(*args)
            except Exception:
                res = None
            self.done.emit(key, res)
        threading.Thread(target=run, daemon=True).start()

# =========================================================================== small widgets


def icon_button(glyph, tip, danger=False, accent=False):
    b = QPushButton(glyph)
    b.setObjectName("icon")
    b.setToolTip(tip)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.setProperty("danger", danger)
    b.setProperty("accent", accent)
    return b


def label(text="", name=None):
    l = QLabel(text)
    if name:
        l.setObjectName(name)
    return l


def card(title=None):
    f = QFrame()
    f.setObjectName("card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(16, 14, 16, 16)
    lay.setSpacing(10)
    if title:
        lay.addWidget(label(title.upper(), "cardTitle"))
    return f, lay


class Pill(QLabel):
    def set(self, text, color, compact=False):
        self.setText("●" if compact else f"●  {text}")
        self.setToolTip(text)
        self.setStyleSheet(f"color:{color}; background:{rgba(color, 0.12)}; border-radius:9px;"
                           f"padding:3px {6 if compact else 10}px; font-size:12px; font-weight:600;")


class Ring(QWidget):
    def __init__(self, name):
        super().__init__()
        self.name, self.value, self.text = name, 0.0, "–"
        self.setFixedSize(78, 96)

    def set(self, value, text):
        self.value, self.text = max(0.0, min(100.0, value)), text
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(7, 5, 64, 64)
        pen = QPen(QColor(255, 255, 255, 16), 7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawEllipse(r)
        if self.value >= 90:
            c1, c2 = RED, "#ff8a5c"
        elif self.value >= 70:
            c1, c2 = YELLOW, ORANGE
        else:
            c1, c2 = ACCENT, ACCENT2
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(c1))
        g.setColorAt(1, QColor(c2))
        pen = QPen(QBrush(g), 7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        if self.value > 0.5:
            p.drawArc(r, 90 * 16, -int(self.value / 100 * 360 * 16))
        p.setPen(QColor(TEXT))
        f = QFont("Segoe UI Variable Display", 12)
        f.setBold(True)
        p.setFont(f)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.text)
        p.setPen(QColor(MUTED))
        p.setFont(QFont("Segoe UI", 9))
        p.drawText(QRectF(0, 74, 78, 20), Qt.AlignmentFlag.AlignCenter, self.name)


class Spinner(QWidget):
    def __init__(self, size=34):
        super().__init__()
        self.setFixedSize(size, size)
        self.angle = 0
        self.timer = QTimer(self, timeout=self._spin, interval=16)

    def _spin(self):
        self.angle = (self.angle + 6) % 360
        self.update()

    def showEvent(self, e):
        self.timer.start()

    def hideEvent(self, e):
        self.timer.stop()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(3, 3, self.width() - 6, self.height() - 6)
        pen = QPen(QColor(255, 255, 255, 18), 3.5)
        p.setPen(pen)
        p.drawEllipse(r)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor(ACCENT))
        g.setColorAt(1, QColor(ACCENT2))
        pen = QPen(QBrush(g), 3.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawArc(r, -self.angle * 16, 100 * 16)

# =========================================================================== login


class LoginDialog(QDialog):
    """The real roblox.com login page. You type your own password; only the session cookie is kept."""

    def __init__(self, parent, slot_no):
        super().__init__(parent)
        self.setWindowTitle(f"Window #{slot_no} · Log in to Roblox  (closes by itself once you're in)")
        self.resize(1000, 760)
        self.cookie = self.user = None
        self.profile = QWebEngineProfile()  # off-the-record: each login is a clean session
        self.profile.setHttpUserAgent(re.sub(r"QtWebEngine/\S+ ", "", self.profile.httpUserAgent()))
        self.page = QWebEnginePage(self.profile)
        view = QWebEngineView(self)
        view.setPage(self.page)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(view)
        self.profile.cookieStore().cookieAdded.connect(self._on_cookie)
        view.load(QUrl("https://www.roblox.com/login"))

    def showEvent(self, e):
        super().showEvent(e)
        style_titlebar(self)

    def _on_cookie(self, c):
        if self.cookie or bytes(c.name()).decode() != ".ROBLOSECURITY":
            return
        value = bytes(c.value()).decode()
        try:
            self.user = get_user(value)
        except Exception:
            return
        self.cookie = value
        QTimer.singleShot(0, self.accept)

    def done(self, r):
        super().done(r)
        self.page.deleteLater()
        self.profile.deleteLater()

# =========================================================================== instance tile


class Host(QWidget):
    """Native, rounded viewport a Roblox window gets docked into. Shows a placeholder when empty."""

    def __init__(self, tile):
        super().__init__()
        self.tile = tile
        self.setAttribute(Qt.WidgetAttribute.WA_NativeWindow)
        self.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors)
        self.setMinimumSize(180, 110)
        self.setAutoFillBackground(True)
        pal = self.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor("#07080b"))
        self.setPalette(pal)

        self.avatar = QLabel()
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title = label("", "gameName")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub = label("", "muted")
        self.sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.spinner = Spinner()
        self.button = QPushButton()
        self.button.setObjectName("primary")
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setMinimumWidth(150)
        lay = QVBoxLayout(self)
        lay.addStretch()
        for w in (self.avatar, self.title, self.sub, self.spinner, self.button):
            lay.addWidget(w, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addStretch()
        lay.setSpacing(8)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        r = self.devicePixelRatioF()
        w, h = int(self.width() * r), int(self.height() * r)
        rad = int(12 * r)
        user32.SetWindowRgn(wintypes.HWND(int(self.winId())), gdi32.CreateRoundRectRgn(0, 0, w + 1, h + 1, rad, rad), True)
        self.tile.fit()


class Tile(QFrame):
    def __init__(self, win, slot):
        super().__init__()
        self.win, self.slot = win, slot
        self.docked = None
        self.saved_style = self.saved_exstyle = 0
        self.last_rect = None
        self.last_status = None
        self.button_action = None
        self.setObjectName("tile")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)

        self.avatar = QLabel()
        self.avatar.setFixedSize(32, 32)
        self.name = label("", "tileName")
        self.idx = label("", "dim")
        self.pill = Pill()
        self.stats = label("", "chip")
        self.btn_play = icon_button(G["play"], "Join", accent=True)
        self.btn_play.clicked.connect(lambda: win.join([slot]))
        self.btn_big = icon_button(G["expand"], "Make big")
        self.btn_big.clicked.connect(lambda: win.toggle_big(self))
        self.btn_stop = icon_button(G["stop"], "Close this Roblox", danger=True)
        self.btn_stop.clicked.connect(lambda: win.close_slots([slot]))
        self.btn_more = icon_button(G["more"], "More")
        self.btn_more.clicked.connect(self._show_menu)

        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(self.name)
        names.addWidget(self.idx)
        head = QHBoxLayout()
        head.setContentsMargins(12, 10, 8, 8)
        head.setSpacing(8)
        head.addWidget(self.avatar)
        head.addLayout(names)
        head.addWidget(self.pill)
        head.addStretch()
        head.addWidget(self.stats)
        for b in (self.btn_play, self.btn_big, self.btn_stop, self.btn_more):
            head.addWidget(b)

        self.host = Host(self)
        self.host.button.clicked.connect(lambda: self.button_action and self.button_action())
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addLayout(head)
        body = QVBoxLayout()
        body.setContentsMargins(8, 0, 8, 8)
        body.addWidget(self.host)
        lay.addLayout(body, 1)

    def _show_menu(self):
        s, win = self.slot, self.win
        m = QMenu(self)
        if s.account:
            m.addAction("Rejoin", lambda: win.rejoin([s]))
            m.addAction("Pop back in" if s.rt.popped else "Pop out as its own window", self.toggle_pop)
            a = QAction("Auto-rejoin", m, checkable=True, checked=s.auto_rejoin)
            a.toggled.connect(self._set_auto_rejoin)
            m.addAction(a)
            m.addSeparator()
            m.addAction("Switch account…", lambda: win.login(s))
            m.addAction("Remove account", lambda: win.forget(s))
            if s.rt.pid:
                m.addAction("Close Roblox", lambda: win.close_slots([s]))
        else:
            m.addAction("Log in…", lambda: win.login(s))
        m.exec(self.btn_more.mapToGlobal(self.btn_more.rect().bottomLeft()))

    def _set_auto_rejoin(self, on):
        self.slot.auto_rejoin = on
        self.win.save()

    # ---- docking
    # Roblox only accepts keyboard/mouse while its own window is the active (foreground) window,
    # so it can't be a child window inside ours. Instead it stays a real top-level window:
    # borderless, owned by the manager (stays above it, minimizes with it, hidden from the taskbar),
    # and kept exactly on top of this card's game area.
    def dock(self, hwnd):
        if user32.IsIconic(hwnd) or user32.IsZoomed(hwnd):
            user32.ShowWindow(hwnd, 9)
        self.saved_style = user32.GetWindowLongPtrW(hwnd, GWL_STYLE) & 0xFFFFFFFF
        self.saved_exstyle = user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE) & 0xFFFFFFFF
        style = (self.saved_style & ~(WS_FRAME_BITS | WS_CHILD)) | WS_POPUP | WS_VISIBLE
        user32.SetWindowLongPtrW(hwnd, GWL_STYLE, style)
        user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, self.saved_exstyle & ~WS_EX_APPWINDOW)
        user32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, int(self.win.winId()))  # owner = manager
        self.docked = hwnd
        self.last_rect = None
        self.fit(force=True)

    def undock(self):
        hwnd, self.docked = self.docked, None
        if hwnd and user32.IsWindow(hwnd):
            user32.SetWindowLongPtrW(hwnd, GWLP_HWNDPARENT, 0)
            user32.SetWindowLongPtrW(hwnd, GWL_STYLE, self.saved_style or 0x14CF0000)
            user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, self.saved_exstyle)
            user32.SetWindowPos(hwnd, None, 120, 120, 1280, 760,
                                SWP_NOZORDER | SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_ASYNC)

    def fit(self, force=False):
        """Glue the Roblox window onto this card's game area (screen pixels)."""
        hwnd = self.docked
        if not hwnd or not user32.IsWindow(hwnd) or self.win.isMinimized():
            return
        r = wintypes.RECT()
        user32.GetWindowRect(wintypes.HWND(int(self.host.winId())), ctypes.byref(r))
        rect = (r.left, r.top, r.right - r.left, r.bottom - r.top)
        if rect == self.last_rect and not force:
            return
        self.last_rect = rect
        flags = SWP_NOZORDER | SWP_NOACTIVATE | SWP_SHOWWINDOW | SWP_ASYNC
        if force:
            flags |= SWP_FRAMECHANGED
        user32.SetWindowPos(hwnd, None, *rect, flags)

    def toggle_pop(self):
        rt = self.slot.rt
        rt.popped = not rt.popped
        if rt.popped:
            self.undock()

    def give_focus(self):
        """Make this Roblox the active window so it gets keyboard + mouse."""
        if self.docked and user32.IsWindow(self.docked):
            user32.SetForegroundWindow(self.docked)

    # ---- drawing state
    def refresh(self, index):
        s, rt, win = self.slot, self.slot.rt, self.win
        compact = self.width() < 470
        tiny = self.width() < 330
        pix = win.avatars.get(s.account["user_id"]) if s.account else None
        letter = (s.name or str(index + 1))[0]
        self.avatar.setPixmap(shaped_pixmap(pix, 32, letter=letter))
        self.name.setText(s.name or f"Window {index + 1}")
        self.idx.setText(f"Window #{index + 1}" if s.account else "Empty slot")
        self.idx.setVisible(not tiny)
        self.pill.set(rt.status if s.account else "No account", status_color(rt.status), compact)
        self.stats.setText(f"CPU {rt.cpu:.0f}%  ·  {rt.ram / GB:.1f} GB  ·  GPU {rt.gpu:.0f}%")
        self.stats.setVisible(bool(rt.pid) and not compact)

        self.btn_play.setVisible(bool(s.account))
        self.btn_play.setText(G["refresh"] if rt.pid else G["play"])
        self.btn_play.setToolTip("Rejoin" if rt.pid else "Join")
        self.btn_stop.setVisible(bool(rt.pid) and not tiny)
        is_big = win.big is self
        self.btn_big.setText(G["shrink"] if is_big else G["expand"])
        self.btn_big.setToolTip("Back to grid" if is_big else "Make big")
        if self.property("active") != is_big:
            self.setProperty("active", is_big)
            self.style().unpolish(self)
            self.style().polish(self)

        if self.docked:
            return
        h = self.host
        loading = rt.status in ("Queued", "Launching", "Loading") or "rejoining" in rt.status
        h.avatar.setPixmap(shaped_pixmap(pix, 64, letter=letter) if s.account else QPixmap())
        h.avatar.setVisible(bool(s.account) and not loading)
        h.spinner.setVisible(loading)
        if not s.account:
            h.title.setText("Empty slot")
            h.sub.setText("Add an account to use this window")
            h.button.setText("＋  Add account")
            self.button_action = lambda: win.login(s)
        elif rt.popped and rt.pid:
            h.title.setText(s.name)
            h.sub.setText("Running in its own window")
            h.button.setText("Pop back in")
            self.button_action = self.toggle_pop
        elif loading:
            h.title.setText(s.name)
            h.sub.setText(rt.status + "…" if not rt.status.endswith("...") else rt.status)
            self.button_action = None
        else:
            h.title.setText(s.name)
            h.sub.setText(rt.status if rt.status.startswith("Error") else "Ready to join")
            h.button.setText("▶  Join game")
            self.button_action = lambda: win.join([s])
        h.button.setVisible(self.button_action is not None)
        h.sub.setStyleSheet(f"color:{RED}" if rt.status.startswith("Error") else "")

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.win.tiles and self in self.win.tiles:
            self.refresh(self.win.tiles.index(self))

# =========================================================================== main window


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Roblox Multi Manager")
        self.resize(1680, 980)
        self.big = None
        self.procs = {}
        self.tiles = []
        self.avatars, self.pending = {}, set()
        self.place = None
        self.gpu = GpuCounters()
        psutil.cpu_percent(None)
        self.fetcher = Fetcher()
        self.fetcher.done.connect(self._fetched)

        data = json.loads(DATA_FILE.read_text()) if DATA_FILE.exists() else {}
        self.slots = [Slot(d) for d in data.get("slots", [])] or [Slot() for _ in range(4)]
        self.settings = {**DEFAULT_SETTINGS, **data.get("settings", {})}
        self.created_days = {}       # user_id -> account age in days
        self.rejoins = []            # timestamps of auto-rejoins (risk meter)
        self.last_afk = time.time()
        self.hot_since = None        # PC protection: when RAM got critical
        self.last_stats = (0.0, 0.0, 0.0, 99)
        self.launcher = Launcher(lambda: self.game.text(),
                                 spacing=lambda: self.settings["launch_delay"],
                                 can_launch=self._can_launch,
                                 before_launch=lambda: apply_roblox_settings(self.settings))
        self.launcher.start()

        central = QWidget()
        central.setObjectName("central")
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_sidebar(data))
        root.addWidget(self._build_main(), 1)
        self.setCentralWidget(central)

        self.set_slot_count(len(self.slots), initial=True)
        self.timer = QTimer(self, timeout=self.tick, interval=2000)
        self.timer.start()
        # keeps each Roblox window glued to its card while you move/resize the manager
        self.glue = QTimer(self, timeout=self.glue_windows, interval=30)
        self.glue.start()
        QTimer.singleShot(150, self.tick)
        self._game_changed()
        self.event_log("Manager started", ACCENT)
        if self.settings["restore_on_exit"]:
            restore_roblox_settings()  # leftovers from last time, if Roblox isn't running
        if self.settings["auto_join"] and any(s.account for s in self.slots) and parse_target(self.game.text())[0]:
            QTimer.singleShot(1500, lambda: self.join(self.slots))
            self.event_log("Auto-join on start", ACCENT)

    # ------------------------------------------------------------------ layout
    def _build_sidebar(self, data):
        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(330)
        outer = QVBoxLayout(side)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("sideInner")
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(18, 20, 18, 18)
        lay.setSpacing(14)
        scroll.setWidget(inner)
        outer.addWidget(scroll)

        # brand
        brand = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(QPixmap.fromImage(render_logo(80)).scaled(
            40, 40, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        texts = QVBoxLayout()
        texts.setSpacing(0)
        texts.addWidget(label("Multi Manager", "brand"))
        texts.addWidget(label("Run every alt in one place", "brandSub"))
        brand.addWidget(logo)
        brand.addSpacing(6)
        brand.addLayout(texts)
        brand.addStretch()
        gear = icon_button(G["settings"], "Settings")
        gear.clicked.connect(self.open_settings)
        brand.addWidget(gear)
        lay.addLayout(brand)
        lay.addSpacing(4)

        # game
        c, cl = card("Game")
        self.game = QLineEdit(data.get("game", ""))
        self.game.setPlaceholderText("Paste game link, private server link or place ID")
        self.game.textChanged.connect(lambda: self.game_timer.start())
        self.game.editingFinished.connect(self.save)
        self.game_timer = QTimer(self, singleShot=True, interval=600, timeout=self._game_changed)
        self.game.setCursorPosition(0)
        cl.addWidget(self.game)
        row = QHBoxLayout()
        row.setSpacing(12)
        self.game_icon = QLabel()
        self.game_icon.setFixedSize(60, 60)
        info = QVBoxLayout()
        info.setSpacing(2)
        self.game_name = label("No game yet", "gameName")
        self.game_name.setWordWrap(True)
        self.game_creator = label("Paste a link above", "dim")
        self.game_playing = QLabel()
        info.addWidget(self.game_name)
        info.addWidget(self.game_creator)
        info.addWidget(self.game_playing)
        info.addStretch()
        row.addWidget(self.game_icon, 0, Qt.AlignmentFlag.AlignTop)
        row.addLayout(info, 1)
        cl.addLayout(row)
        self.game_icon.setPixmap(self._game_placeholder())
        lay.addWidget(c)

        # instances
        c, cl = card("Instances")
        row = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(label("Roblox windows", "muted"))
        self.run_summary = label("", "dim")
        col.addWidget(self.run_summary)
        row.addLayout(col)
        row.addStretch()
        minus = QPushButton(G["minus"])
        minus.setObjectName("stepBtn")
        minus.clicked.connect(lambda: self.set_slot_count(len(self.slots) - 1))
        plus = QPushButton(G["add"])
        plus.setObjectName("stepBtn")
        plus.clicked.connect(lambda: self.set_slot_count(len(self.slots) + 1))
        self.count_label = label("", "big")
        self.count_label.setFixedWidth(40)
        self.count_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        for w in (minus, self.count_label, plus):
            w.setCursor(Qt.CursorShape.PointingHandCursor)
            row.addWidget(w)
        cl.addLayout(row)
        self.join_all = QPushButton("▶   Join all")
        self.join_all.setObjectName("primary")
        self.join_all.setCursor(Qt.CursorShape.PointingHandCursor)
        self.join_all.clicked.connect(lambda: self.join(self.slots))
        close_all = QPushButton("Close all")
        close_all.setObjectName("ghostDanger")
        close_all.setCursor(Qt.CursorShape.PointingHandCursor)
        close_all.clicked.connect(lambda: self.close_slots(self.slots))
        cl.addWidget(self.join_all)
        cl.addWidget(close_all)
        lay.addWidget(c)

        # performance
        c, cl = card("Performance")
        rings = QHBoxLayout()
        self.ring_cpu, self.ring_ram, self.ring_gpu = Ring("CPU"), Ring("RAM"), Ring("GPU")
        for r in (self.ring_cpu, self.ring_ram, self.ring_gpu):
            rings.addWidget(r)
        cl.addLayout(rings)
        self.perf_rows = {}
        for key, name in (("ram", "Memory"), ("rbx", "Roblox RAM"), ("vram", "Roblox VRAM")):
            r = QHBoxLayout()
            r.addWidget(label(name, "muted"))
            r.addStretch()
            v = QLabel()
            r.addWidget(v)
            cl.addLayout(r)
            self.perf_rows[key] = v
        cap = QHBoxLayout()
        cap.addWidget(label("Capacity", "muted"))
        cap.addStretch()
        self.cap_label = QLabel()
        cap.addWidget(self.cap_label)
        cl.addLayout(cap)
        self.cap_bar = QProgressBar()
        self.cap_bar.setTextVisible(False)
        cl.addWidget(self.cap_bar)
        self.guard_label = label("", "dim")
        self.guard_label.setWordWrap(True)
        cl.addWidget(self.guard_label)
        lay.addWidget(c)

        # risk
        c, cl = card("Risk estimate")
        c.setToolTip("Estimated from your setup and live PC load. Not an official Roblox number.")
        self.risk = {}
        for key, name in (("rbx", "Roblox problems"), ("pc", "PC crash")):
            row = QHBoxLayout()
            row.addWidget(label(name, "muted"))
            row.addStretch()
            value = QLabel()
            row.addWidget(value)
            cl.addLayout(row)
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setRange(0, 100)
            cl.addWidget(bar)
            self.risk[key] = (value, bar)
        self.risk_why = label("", "dim")
        self.risk_why.setWordWrap(True)
        cl.addWidget(self.risk_why)
        lay.addWidget(c)

        # activity
        c, cl = card("Activity")
        self.activity = QVBoxLayout()
        self.activity.setSpacing(8)
        cl.addLayout(self.activity)
        lay.addWidget(c)
        lay.addStretch()
        return side

    def _build_main(self):
        main = QWidget()
        lay = QVBoxLayout(main)
        lay.setContentsMargins(22, 18, 22, 22)
        lay.setSpacing(14)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(label("Instances", "h1"))
        self.subtitle = label("", "muted")
        titles.addWidget(self.subtitle)
        head.addLayout(titles)
        head.addStretch()
        self.back_btn = QPushButton("Back to grid")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(lambda: self.toggle_big(None))
        head.addWidget(self.back_btn)
        lay.addLayout(head)
        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(14)
        self.grid.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.grid_host, 1)
        return main

    def _game_placeholder(self):
        pm = QPixmap(120, 120)
        pm.setDevicePixelRatio(2)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor("#1f2230"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(0, 0, 60, 60), 12, 12)
        p.setPen(QColor(DIM))
        f = QFont("Segoe Fluent Icons", 18)
        p.setFont(f)
        p.drawText(QRectF(0, 0, 60, 60), Qt.AlignmentFlag.AlignCenter, G["game"])
        p.end()
        return pm

    def set_slot_count(self, n, initial=False):
        n = max(1, min(40, n))
        if not initial and n < len(self.slots):
            gone = self.slots[n:]
            running = [s for s in gone if s.rt.pid]
            if running and QMessageBox.question(self, "Fewer windows",
                                                f"Close {len(running)} running Roblox window(s) at the end?") \
                    != QMessageBox.StandardButton.Yes:
                return
            self.close_slots(gone)
        while len(self.slots) < n:
            self.slots.append(Slot())
        del self.slots[n:]
        while len(self.tiles) > n:
            t = self.tiles.pop()
            t.undock()
            if self.big is t:
                self.big = None
            t.setParent(None)
            t.deleteLater()
        while len(self.tiles) < n:
            self.tiles.append(Tile(self, self.slots[len(self.tiles)]))
        self.count_label.setText(str(n))
        self.relayout()
        self.save()

    def relayout(self):
        for i in range(self.grid.rowCount()):
            self.grid.setRowStretch(i, 0)
        for i in range(self.grid.columnCount()):
            self.grid.setColumnStretch(i, 0)
        for t in self.tiles:
            self.grid.removeWidget(t)
        n = len(self.tiles)
        if self.big is None:
            cols = math.ceil(math.sqrt(n))
            rows = math.ceil(n / cols)
            for i, t in enumerate(self.tiles):
                self.grid.addWidget(t, i // cols, i % cols)
            for c in range(cols):
                self.grid.setColumnStretch(c, 1)
            for r in range(rows):
                self.grid.setRowStretch(r, 1)
        else:
            others = [t for t in self.tiles if t is not self.big]
            self.grid.addWidget(self.big, 0, 0, max(1, len(others)), 1)
            for r, t in enumerate(others):
                self.grid.addWidget(t, r, 1)
                self.grid.setRowStretch(r, 1)
            self.grid.setColumnStretch(0, 4)
            self.grid.setColumnStretch(1, 1 if others else 0)
        self.back_btn.setVisible(self.big is not None)
        self.refresh_tiles()

    def refresh_tiles(self):
        for i, t in enumerate(self.tiles):
            t.refresh(i)

    def toggle_big(self, tile):
        self.big = None if (tile is None or self.big is tile) else tile
        self.relayout()
        if self.big:
            QTimer.singleShot(120, self.big.give_focus)

    # ------------------------------------------------------------------ data
    def save(self):
        DATA_FILE.write_text(json.dumps({"game": self.game.text(), "settings": self.settings,
                                         "slots": [s.to_dict() for s in self.slots]}, indent=2))

    def _game_changed(self):
        place, _ = parse_target(self.game.text())
        if place == self.place:
            return
        self.place = place
        self.game_playing.setText("")
        if not place:
            self.game_icon.setPixmap(self._game_placeholder())
            self.game_name.setText("No game yet" if not self.game.text().strip() else "Link not recognised")
            self.game_creator.setText("Paste a link above")
            return
        self.game_name.setText("Loading game…")
        self.game_creator.setText(f"Place {place}")
        self.fetcher.get(f"game:{place}", fetch_game, place)

    def _fetched(self, key, res):
        kind, _, ident = key.partition(":")
        if kind == "avatar":
            pm = QPixmap()
            if res and pm.loadFromData(res):
                self.avatars[int(ident)] = pm
            else:
                QTimer.singleShot(15000, lambda: self.pending.discard(int(ident)))  # retry later
            self.refresh_tiles()
        elif kind == "created":
            self.created_days[int(ident)] = res
        elif kind == "game" and ident == self.place:
            if not res:
                self.game_name.setText("Couldn't load game info")
                return
            pm = QPixmap()
            if res["img"] and pm.loadFromData(res["img"]):
                self.game_icon.setPixmap(shaped_pixmap(pm, 60, radius=12))
            self.game_name.setText(res["name"])
            self.game_creator.setText(f"by {res['creator']}")
            self.game_playing.setText(f"<span style='color:{GREEN}'>●</span> "
                                      f"<span style='color:{MUTED}'>{short_num(res['playing'])} playing</span>")
            self.save()

    def _want_avatar(self, slot):
        uid = slot.account and slot.account.get("user_id")
        if uid and uid not in self.avatars and uid not in self.pending:
            self.pending.add(uid)
            self.fetcher.get(f"avatar:{uid}", fetch_avatar, uid)
            self.fetcher.get(f"created:{uid}", fetch_account_age, uid)

    def event_log(self, text, color=MUTED):
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        dot = QLabel("●")
        dot.setStyleSheet(f"color:{color}; font-size:9px")
        t = QLabel(text)
        t.setWordWrap(True)
        tm = label(time.strftime("%H:%M"), "dim")
        h.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)
        h.addWidget(t, 1)
        h.addWidget(tm, 0, Qt.AlignmentFlag.AlignTop)
        self.activity.insertWidget(0, row)
        while self.activity.count() > 7:
            w = self.activity.takeAt(self.activity.count() - 1).widget()
            w.deleteLater()

    # ------------------------------------------------------------------ actions
    def login(self, slot):
        no = self.slots.index(slot) + 1
        dlg = LoginDialog(self, no)
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.cookie:
            return
        name = dlg.user["name"]
        other = next((i + 1 for i, s in enumerate(self.slots) if s is not slot and s.name == name), None)
        if other:
            QMessageBox.warning(self, "Same account", f"{name} is already in window #{other}.\n"
                                                      "Use a different account for each window.")
            return
        if slot.rt.pid:
            self.close_slots([slot])
        slot.account = {"name": name, "user_id": dlg.user["id"], "cookie": protect(dlg.cookie)}
        self.save()
        self.event_log(f"{name} added to window #{no}", ACCENT)
        self.tick()

    def forget(self, slot):
        if slot.account and QMessageBox.question(self, "Remove account",
                                                 f"Remove {slot.name} from this window?") \
                == QMessageBox.StandardButton.Yes:
            self.close_slots([slot])
            self.event_log(f"{slot.name} removed", DIM)
            slot.account = None
            self.save()
            self.tick()

    def join(self, slots):
        if not parse_target(self.game.text())[0]:
            QMessageBox.warning(self, "Game link", "Paste a game link first\n(e.g. https://www.roblox.com/games/123456/...).")
            self.game.setFocus()
            return
        self.save()
        for s in slots:
            if s.account and not s.rt.pid:
                s.rt.want, s.rt.fails, s.rt.next_attempt = True, 0, 0
                self.launcher.submit(s)
            elif s.account and s.rt.pid:
                self.rejoin([s])
        self.tick()

    def rejoin(self, slots):
        for s in slots:
            if not s.account:
                continue
            if s.rt.pid:
                self._drop_window(s)
                kill(s.rt.pid)
                s.rt.pid = None
            s.rt.want, s.rt.fails = True, 0
            self.launcher.submit(s)

    def close_slots(self, slots):
        for s in slots:
            s.rt.want = False
            self._drop_window(s)
            if s.rt.pid:
                kill(s.rt.pid)
            s.rt.pid = s.rt.hwnd = None
            s.rt.status = "Offline"
        self.refresh_tiles()

    def _drop_window(self, slot):
        for t in self.tiles:
            if t.slot is slot:
                t.docked = None

    # ------------------------------------------------------------------ monitoring
    def _restart(self, slot, reason):
        rt = slot.rt
        if not slot.auto_rejoin:
            rt.status = reason
            return
        self._drop_window(slot)
        if rt.pid:
            kill(rt.pid)
        rt.pid = rt.hwnd = None
        rt.status = f"{reason} - rejoining"
        rt.next_attempt = time.time() + RESTART_DELAY
        self.rejoins.append(time.time())

    def _find_log(self, rt):
        claimed = {s.rt.log for s in self.slots if s.rt.log}
        try:
            logs = [p for p in LOG_DIR.glob("*.log")
                    if "Player" in p.name and p not in claimed and p.stat().st_ctime >= rt.launch_time - 2]
            return min(logs, key=lambda p: p.stat().st_ctime) if logs else None
        except OSError:
            return None

    def _scan_log(self, rt):
        try:
            with open(rt.log, "r", encoding="utf-8", errors="ignore") as f:
                f.seek(rt.log_pos)
                text = f.read()
                rt.log_pos = f.tell()
        except OSError:
            return
        for line in text.lower().splitlines():
            if any(p in line for p in OK_PATTERNS):
                rt.joined, rt.dc_time = True, None
            elif any(p in line for p in DC_PATTERNS) and rt.dc_time is None:
                rt.dc_time = time.time()

    def tick(self):
        now = time.time()
        for slot, tile in zip(self.slots, self.tiles):
            self._want_avatar(slot)
            rt = slot.rt
            if rt.pid:
                if not is_roblox(rt.pid):
                    tile.docked = None
                    rt.pid = rt.hwnd = None
                    if rt.want and slot.auto_rejoin:
                        rt.status = "Closed/crashed - rejoining"
                        rt.next_attempt = now + RESTART_DELAY
                        self.rejoins.append(now)
                    else:
                        rt.want, rt.status = False, "Offline"
                else:
                    if not (rt.hwnd and user32.IsWindow(rt.hwnd)):
                        rt.hwnd = find_window(rt.pid)
                        tile.docked = None
                    if rt.hwnd and not rt.popped and tile.docked != rt.hwnd:
                        tile.dock(rt.hwnd)
                    if rt.log is None and now - rt.launch_time < 120:
                        rt.log = self._find_log(rt)
                    if rt.log:
                        self._scan_log(rt)
                    if rt.hwnd and user32.IsHungAppWindow(rt.hwnd):
                        rt.hung_since = rt.hung_since or now
                    else:
                        rt.hung_since = None

                    if rt.dc_time and now - rt.dc_time > DISCONNECT_GRACE:
                        self._restart(slot, "Disconnected")
                    elif rt.hung_since and now - rt.hung_since > HANG_LIMIT:
                        self._restart(slot, "Frozen")
                    elif rt.dc_time:
                        rt.status = "Connection lost..."
                    elif rt.hung_since:
                        rt.status = "Not responding..."
                    else:
                        rt.status = "In game" if rt.joined else "Loading"
            elif rt.want and slot.auto_rejoin and not rt.queued and now >= rt.next_attempt:
                self.launcher.submit(slot)

            if rt.status != tile.last_status and slot.account:
                if rt.status == "In game":
                    self.event_log(f"{slot.name} joined the game", GREEN)
                elif rt.status.startswith("Error"):
                    self.event_log(f"{slot.name}: {rt.status[7:]}", RED)
                elif "rejoining" in rt.status:
                    self.event_log(f"{slot.name}: {rt.status.lower()}", ORANGE)
                tile.last_status = rt.status
        self.update_stats()
        self._background_priority()
        self._protect_pc(now)
        self._anti_afk(now)
        self.refresh_tiles()

    # ------------------------------------------------------------------ helpers run every tick
    def _background_priority(self):
        fg = user32.GetForegroundWindow()
        for s in self.slots:
            if s.rt.pid:
                set_priority(s.rt.pid, self.settings["bg_priority"] and s.rt.hwnd != fg)

    def _can_launch(self):
        """PC protection: don't open another window while RAM is already high."""
        if not self.settings["guard"]:
            return True
        return psutil.virtual_memory().percent < self.settings["guard_ram"]

    def _protect_pc(self, now):
        if not self.settings["guard"]:
            self.guard_label.setText("PC protection is off")
            return
        ram = psutil.virtual_memory().percent
        limit = self.settings["guard_ram"]
        critical = ram >= min(97, limit + 5)
        if not critical:
            self.hot_since = None
            self.guard_label.setText(f"🛡 PC protection on · new windows wait if RAM ≥ {limit}%")
            return
        self.hot_since = self.hot_since or now
        self.guard_label.setText(f"<span style='color:{RED}'>🛡 RAM critical ({ram:.0f}%) – "
                                 f"new windows are on hold</span>")
        if self.settings["guard_kill"] and now - self.hot_since > 15:
            fg = user32.GetForegroundWindow()
            victims = [s for s in self.slots if s.rt.pid and s.rt.hwnd != fg]
            if victims:
                v = max(victims, key=lambda s: s.rt.launch_time)  # newest one you're not playing
                self.event_log(f"PC protection closed {v.name} (RAM {ram:.0f}%)", RED)
                self.close_slots([v])
                self.hot_since = now

    def _anti_afk(self, now):
        if not self.settings["anti_afk"]:
            return
        if now - self.last_afk < self.settings["afk_minutes"] * 60:
            return
        if idle_seconds() < 4:      # you're using the PC right now - try again in 30 s
            self.last_afk = now - self.settings["afk_minutes"] * 60 + 30
            return
        self.last_afk = now
        fg = user32.GetForegroundWindow()
        hwnds = [s.rt.hwnd for s in self.slots if s.rt.status == "In game" and s.rt.hwnd and s.rt.hwnd != fg]
        n = anti_afk_pulse(hwnds)
        if n:
            self.event_log(f"Anti-AFK: kept {n} window(s) active", ACCENT)

    def _update_risk(self, cpu, ram, gpu, room, running):
        self.rejoins = [t for t in self.rejoins if time.time() - t < 3600]
        ages = [self.created_days.get(s.account["user_id"]) for s in self.slots if s.account and s.rt.pid]
        r1, f1 = roblox_risk(running, ages, self.settings, len(self.rejoins))
        r2, f2 = pc_risk(cpu, ram, gpu, room)
        for key, val in (("rbx", r1), ("pc", r2)):
            color = GREEN if val < 25 else YELLOW if val < 50 else ORANGE if val < 75 else RED
            text, bar = self.risk[key]
            text.setText(f"<b style='color:{color}'>{val}%</b> <span style='color:{MUTED}'>{level(val)}</span>")
            bar.setValue(val)
            bar.setStyleSheet(f"QProgressBar::chunk{{background:{color};border-radius:4px}}")
        why = [f"+{int(p)}  {t}" for p, t in (f1[:3] + f2[:1])]
        self.risk_why.setText("<br>".join(why) if why else "Nothing risky right now")

    def update_stats(self):
        ncpu = psutil.cpu_count() or 1
        gpu_pid, vram_pid = self.gpu.sample()
        running = [s for s in self.slots if s.rt.pid]
        for s in running:
            rt = s.rt
            p = self.procs.get(rt.pid)
            try:
                if p is None:
                    p = self.procs[rt.pid] = psutil.Process(rt.pid)
                    p.cpu_percent(None)
                rt.cpu = p.cpu_percent(None) / ncpu
                rt.ram = p.memory_info().rss
            except psutil.Error:
                rt.cpu, rt.ram = 0, 0
            rt.gpu = gpu_pid.get(rt.pid, 0.0)
            rt.vram = vram_pid.get(rt.pid, 0)
        alive = {s.rt.pid for s in running}
        self.procs = {k: v for k, v in self.procs.items() if k in alive}

        vm = psutil.virtual_memory()
        cpu = psutil.cpu_percent(None)
        self.ring_cpu.set(cpu, f"{cpu:.0f}%")
        self.ring_ram.set(vm.percent, f"{vm.percent:.0f}%")
        g = 0.0
        if self.gpu.ok:
            g = min(100.0, sum(gpu_pid.values()))
            self.ring_gpu.set(g, f"{g:.0f}%")
        else:
            self.ring_gpu.set(0, "n/a")
        rbx = sum(s.rt.ram for s in running)
        self.perf_rows["ram"].setText(f"{vm.used / GB:.1f} / {vm.total / GB:.0f} GB")
        self.perf_rows["rbx"].setText(f"{rbx / GB:.1f} GB")
        self.perf_rows["vram"].setText(f"{sum(s.rt.vram for s in running) / GB:.1f} GB" if self.gpu.ok else "n/a")
        per = max(0.3 * GB, rbx / len(running)) if running else 1.3 * GB
        room = max(0, int((vm.available - 1.5 * GB) / per))
        total = len(running) + room
        self.cap_bar.setRange(0, max(1, total))
        self.cap_bar.setValue(len(running))
        hot = vm.percent > 90 or cpu > 95
        self.cap_label.setText(f"<span style='color:{RED if hot else TEXT}'>"
                               f"{'PC maxed out' if hot else f'~{room} more fit'}</span>")
        self._update_risk(cpu, vm.percent, g, room, len(running))

        in_game = sum(1 for s in self.slots if s.rt.status == "In game")
        loading = sum(1 for s in self.slots if s.rt.pid and s.rt.status != "In game") + \
            sum(1 for s in self.slots if s.rt.queued)
        accounts = sum(1 for s in self.slots if s.account)
        self.run_summary.setText(f"{in_game} in game · {loading} loading")
        parts = [f"{len(self.slots)} windows", f"{accounts} logged in", f"{in_game} in game"]
        if loading:
            parts.append(f"{loading} loading")
        self.subtitle.setText("  ·  ".join(parts))
        self.join_all.setEnabled(accounts > 0)

    # ------------------------------------------------------------------ window
    def showEvent(self, e):
        super().showEvent(e)
        style_titlebar(self)
        self.register_hotkeys()

    # global hotkeys: work even while you're playing inside a Roblox window
    HOTKEY_GRID = 100

    def register_hotkeys(self):
        hwnd = wintypes.HWND(int(self.winId()))
        for i in range(1, 10):
            user32.UnregisterHotKey(hwnd, i)
        user32.UnregisterHotKey(hwnd, self.HOTKEY_GRID)
        if not self.settings["hotkeys"]:
            return
        mods = 0x0001 | 0x0002 | 0x4000  # Alt + Ctrl, no auto-repeat
        for i in range(1, 10):
            user32.RegisterHotKey(hwnd, i, mods, 0x30 + i)        # Ctrl+Alt+1..9
        user32.RegisterHotKey(hwnd, self.HOTKEY_GRID, mods, 0x47)  # Ctrl+Alt+G

    def nativeEvent(self, event_type, message):
        try:
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == 0x0312:  # WM_HOTKEY
                hid = int(msg.wParam)
                if hid == self.HOTKEY_GRID:
                    self.toggle_big(None)
                    self.activateWindow()
                elif 1 <= hid <= len(self.tiles):
                    t = self.tiles[hid - 1]
                    if self.big is not t:
                        self.toggle_big(t)
                    QTimer.singleShot(150, t.give_focus)
                return True, 0
        except Exception:
            pass
        return super().nativeEvent(event_type, message)

    def open_settings(self):
        dlg = SettingsDialog(self, dict(self.settings))
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.settings.update(dlg.values())
            self.save()
            self.register_hotkeys()
            self.event_log("Settings saved", ACCENT)
            self.tick()

    def glue_windows(self):
        for t in self.tiles:
            t.fit()

    def moveEvent(self, e):
        super().moveEvent(e)
        self.glue_windows()

    def closeEvent(self, e):
        self.save()
        running = [s for s in self.slots if s.rt.pid]
        if running:
            box = QMessageBox(self)
            box.setWindowTitle("Quit")
            box.setText(f"{len(running)} Roblox window(s) are still running.")
            close_btn = box.addButton("Close them", QMessageBox.ButtonRole.DestructiveRole)
            keep_btn = box.addButton("Keep them open", QMessageBox.ButtonRole.AcceptRole)
            box.addButton(QMessageBox.StandardButton.Cancel)
            box.exec()
            if box.clickedButton() not in (close_btn, keep_btn):
                e.ignore()
                return
            if box.clickedButton() is close_btn:
                self.close_slots(running)
        for t in self.tiles:
            t.undock()
        for s in self.slots:
            if s.rt.pid:
                set_priority(s.rt.pid, False)
        if self.settings["restore_on_exit"]:  # skipped automatically while Roblox is still open
            try:
                restore_roblox_settings()
            except Exception:
                pass
        super().closeEvent(e)


def main():
    set_app_id()
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    pal = QPalette()
    for role, c in ((QPalette.ColorRole.Window, BG), (QPalette.ColorRole.WindowText, TEXT),
                    (QPalette.ColorRole.Base, BG), (QPalette.ColorRole.Text, TEXT),
                    (QPalette.ColorRole.Button, CARD_HI), (QPalette.ColorRole.ButtonText, TEXT),
                    (QPalette.ColorRole.Highlight, ACCENT), (QPalette.ColorRole.HighlightedText, "#ffffff")):
        pal.setColor(role, QColor(c))
    app.setPalette(pal)
    app.setStyleSheet(QSS)
    app.setWindowIcon(QIcon(str(ensure_icon())))
    if "--selftest" in sys.argv:  # build check: does the login browser load roblox.com?
        dlg = LoginDialog(None, 1)
        dlg.show()

        def finish():
            title = dlg.page.title()
            (APP_DIR / "selftest.txt").write_text(title, encoding="utf-8")
            app.exit(0 if "roblox" in title.lower() else 1)
        QTimer.singleShot(12000, finish)
        sys.exit(app.exec())
    already = bool(roblox_pids())
    mutex = hold_singleton_mutex()  # keep the handle for the whole session
    win = MainWindow()
    win.show()
    if already:
        QMessageBox.warning(win, "Roblox already open",
                            "Roblox was already open when the manager started, so multiple windows may not work.\n"
                            "Close all Roblox windows, then restart the manager.")
    code = app.exec()
    del mutex
    sys.exit(code)


if __name__ == "__main__":
    main()
