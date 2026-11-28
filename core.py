"""
Roblox Multi Manager - core logic (no UI): logins, launching, multi-instance,
window docking helpers, auto-rejoin detection, GPU counters.
"""
import base64
import ctypes
import os
import queue
import sys
import random
import re
import shlex
import subprocess
import threading
import time
import winreg
from collections import defaultdict
from ctypes import wintypes
from pathlib import Path
from urllib.parse import quote

import psutil
import requests

FROZEN = getattr(sys, "frozen", False)   # running as the downloaded .exe
# Where accounts.json / settings live: next to the .exe, or next to the scripts when run from source.
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
DATA_FILE = APP_DIR / "accounts.json"
LOG_DIR = Path(os.environ["LOCALAPPDATA"]) / "Roblox" / "logs"
PLAYER_EXE = "RobloxPlayerBeta.exe"

RESTART_DELAY = 5        # seconds before rejoining
DISCONNECT_GRACE = 15    # a disconnect must last this long (teleports reconnect fast)
HANG_LIMIT = 45          # seconds "Not responding" before restart
LAUNCH_SPACING = 8       # seconds between two launches
MAX_FAILS = 5            # give up after this many failed launches in a row
GB = 1024 ** 3

DC_PATTERNS = ("sending disconnect with reason", "lost connection with reason",
               "disconnection notification", "connection lost")
OK_PATTERNS = ("joining game", "connection accepted from", "replicator created", "teleport")

# =========================================================================== Win32

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
crypt32 = ctypes.windll.crypt32

EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [EnumWindowsProc, wintypes.LPARAM]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
for _fn in ("IsWindow", "IsWindowVisible", "IsIconic", "IsZoomed", "IsHungAppWindow", "SetFocus"):
    getattr(user32, _fn).argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]
user32.SetParent.restype = wintypes.HWND
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, wintypes.UINT]
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.LocalFree.argtypes = [ctypes.c_void_p]

GWL_STYLE = -16
WS_CHILD, WS_VISIBLE, WS_POPUP = 0x40000000, 0x10000000, 0x80000000
WS_FRAME_BITS = 0x00C00000 | 0x00040000 | 0x00080000 | 0x00020000 | 0x00010000  # caption, resize, sysmenu, min, max
SWP_NOZORDER, SWP_NOACTIVATE, SWP_FRAMECHANGED, SWP_SHOWWINDOW, SWP_ASYNC = 0x4, 0x10, 0x20, 0x40, 0x4000


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, encrypt: bool) -> bytes:
    buf = ctypes.create_string_buffer(data, len(data))
    blob_in = DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()
    fn = crypt32.CryptProtectData if encrypt else crypt32.CryptUnprotectData
    if not fn(ctypes.byref(blob_in), None, None, None, None, 0x1, ctypes.byref(blob_out)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))


def protect(text):
    return base64.b64encode(_dpapi(text.encode(), True)).decode()


def unprotect(text):
    return _dpapi(base64.b64decode(text), False).decode()


def hold_singleton_mutex():
    """Owning Roblox's single-instance mutex lets several clients run at once."""
    return kernel32.CreateMutexW(None, True, "ROBLOX_singletonMutex")


def find_window(pid):
    found = []

    def cb(hwnd, _):
        p = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(128)
            user32.GetWindowTextW(hwnd, buf, 128)
            if buf.value.startswith("Roblox"):
                found.append(hwnd)
                return False
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    return found[0] if found else None

# =========================================================================== GPU stats (Windows perf counters)


class _FmtValue(ctypes.Structure):
    _fields_ = [("CStatus", wintypes.DWORD), ("doubleValue", ctypes.c_double)]


class _FmtItem(ctypes.Structure):
    _fields_ = [("szName", ctypes.c_wchar_p), ("FmtValue", _FmtValue)]


class GpuCounters:
    """Reads GPU usage per process from Windows' own counters (same numbers Task Manager shows)."""
    PDH_MORE_DATA = 0x800007D2
    FMT = 0x200 | 0x8000  # double, no 100 cap

    def __init__(self):
        self.ok = False
        try:
            self.pdh = ctypes.windll.pdh
            self.pdh.PdhOpenQueryW.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(wintypes.HANDLE)]
            self.pdh.PdhAddEnglishCounterW.argtypes = [wintypes.HANDLE, wintypes.LPCWSTR, ctypes.c_size_t,
                                                      ctypes.POINTER(wintypes.HANDLE)]
            self.pdh.PdhCollectQueryData.argtypes = [wintypes.HANDLE]
            self.pdh.PdhGetFormattedCounterArrayW.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                             ctypes.POINTER(wintypes.DWORD),
                                                             ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
            for f in ("PdhOpenQueryW", "PdhAddEnglishCounterW", "PdhCollectQueryData", "PdhGetFormattedCounterArrayW"):
                getattr(self.pdh, f).restype = wintypes.DWORD
            self.q = wintypes.HANDLE()
            self.util = wintypes.HANDLE()
            self.vram = wintypes.HANDLE()
            if self.pdh.PdhOpenQueryW(None, 0, ctypes.byref(self.q)):
                return
            if self.pdh.PdhAddEnglishCounterW(self.q, r"\GPU Engine(*engtype_3D)\Utilization Percentage", 0,
                                              ctypes.byref(self.util)):
                return
            self.pdh.PdhAddEnglishCounterW(self.q, r"\GPU Process Memory(*)\Dedicated Usage", 0,
                                           ctypes.byref(self.vram))
            self.pdh.PdhCollectQueryData(self.q)
            self.ok = True
        except Exception:
            self.ok = False

    def _read(self, counter):
        per_pid = defaultdict(float)
        size, count = wintypes.DWORD(0), wintypes.DWORD(0)
        if self.pdh.PdhGetFormattedCounterArrayW(counter, self.FMT, ctypes.byref(size), ctypes.byref(count),
                                                 None) != self.PDH_MORE_DATA:
            return per_pid
        buf = (ctypes.c_byte * size.value)()
        if self.pdh.PdhGetFormattedCounterArrayW(counter, self.FMT, ctypes.byref(size), ctypes.byref(count), buf):
            return per_pid
        items = ctypes.cast(buf, ctypes.POINTER(_FmtItem))
        for i in range(count.value):
            it = items[i]
            if it.FmtValue.CStatus in (0, 1) and it.szName:
                m = re.match(r"pid_(\d+)_", it.szName)
                if m:
                    per_pid[int(m.group(1))] += it.FmtValue.doubleValue
        return per_pid

    def sample(self):
        """-> (gpu % per pid, dedicated VRAM bytes per pid)"""
        if not self.ok:
            return {}, {}
        try:
            self.pdh.PdhCollectQueryData(self.q)
            return self._read(self.util), (self._read(self.vram) if self.vram else {})
        except Exception:
            return {}, {}

# =========================================================================== Roblox web


def _session(cookie):
    s = requests.Session()
    s.cookies.set(".ROBLOSECURITY", cookie, domain=".roblox.com")
    s.headers["Referer"] = "https://www.roblox.com/"
    return s


def get_user(cookie):
    r = _session(cookie).get("https://users.roblox.com/v1/users/authenticated", timeout=15)
    r.raise_for_status()
    return r.json()


def get_auth_ticket(cookie):
    s = _session(cookie)
    url = "https://auth.roblox.com/v1/authentication-ticket"
    headers = {"Content-Type": "application/json", "RBXAuthenticationNegotiation": "1"}
    r = s.post(url, headers=headers, timeout=15)
    if r.headers.get("x-csrf-token"):
        headers["X-CSRF-TOKEN"] = r.headers["x-csrf-token"]
        r = s.post(url, headers=headers, timeout=15)
    ticket = r.headers.get("rbx-authentication-ticket")
    if not ticket:
        if r.status_code == 401:
            raise RuntimeError("login expired - log in again")
        raise RuntimeError(f"auth failed (HTTP {r.status_code})")
    return ticket


def parse_target(text):
    """Place ID, game link, or private-server link with privateServerLinkCode=."""
    text = (text or "").strip()
    if not text:
        return None, None
    code = re.search(r"privateServerLinkCode=([\w-]+)", text)
    place = re.search(r"/games/(\d+)", text) or re.fullmatch(r"(\d+)", text) or re.search(r"placeId=(\d+)", text)
    return (place.group(1) if place else None), (code.group(1) if code else None)


def launch_url(ticket, place_id, link_code=None):
    tracker = random.randint(10**11, 10**12 - 1)
    if link_code:
        pl = (f"https://www.roblox.com/Game/PlaceLauncher.ashx?request=RequestPrivateGame"
              f"&placeId={place_id}&linkCode={link_code}")
    else:
        pl = (f"https://www.roblox.com/Game/PlaceLauncher.ashx?request=RequestGame"
              f"&browserTrackerId={tracker}&placeId={place_id}&isPlayTogetherGame=false")
    return (f"roblox-player:1+launchmode:play+gameinfo:{ticket}+launchtime:{int(time.time() * 1000)}"
            f"+placelauncherurl:{quote(pl, safe='')}+browsertrackerid:{tracker}"
            f"+robloxLocale:en_us+gameLocale:en_us+channel:")


def start_protocol(url):
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r"roblox-player\shell\open\command") as k:
            exe = shlex.split(winreg.QueryValue(k, None), posix=False)[0].strip('"')
        subprocess.Popen([exe, url])
    except OSError:
        os.startfile(url)


def roblox_pids():
    return {p.pid for p in psutil.process_iter(["name"]) if p.info["name"] == PLAYER_EXE}


def is_roblox(pid):
    try:
        return psutil.Process(pid).name() == PLAYER_EXE
    except psutil.Error:
        return False


def kill(pid):
    try:
        psutil.Process(pid).kill()
    except psutil.Error:
        pass

# =========================================================================== state


class Runtime:
    def __init__(self):
        self.want = False
        self.queued = False
        self.pid = None
        self.hwnd = None
        self.status = "Offline"
        self.launch_time = 0.0
        self.next_attempt = 0.0
        self.fails = 0
        self.log = None
        self.log_pos = 0
        self.joined = False
        self.dc_time = None
        self.hung_since = None
        self.popped = False       # user popped the window out of the manager
        self.cpu = self.gpu = 0.0
        self.ram = self.vram = 0


class Slot:
    def __init__(self, d=None):
        d = d or {}
        self.account = d.get("account")       # {"name", "user_id", "cookie"(encrypted)} or None
        self.auto_rejoin = d.get("auto_rejoin", True)
        self.rt = Runtime()

    @property
    def name(self):
        return self.account["name"] if self.account else None

    def to_dict(self):
        return {"account": self.account, "auto_rejoin": self.auto_rejoin}


class Launcher(threading.Thread):
    """Launches one client at a time so each new Roblox process can be matched to its slot."""

    def __init__(self, game_link, spacing=lambda: LAUNCH_SPACING, can_launch=lambda: True,
                 before_launch=lambda: None, on_launched=lambda slot: None):
        super().__init__(daemon=True)
        self.q = queue.Queue()
        self.game_link = game_link
        self.spacing = spacing              # seconds between launches
        self.can_launch = can_launch        # PC protection: False = wait
        self.before_launch = before_launch  # apply graphics / FPS / volume settings
        self.on_launched = on_launched

    def submit(self, slot):
        if not slot.rt.queued and not slot.rt.pid:
            slot.rt.queued = True
            slot.rt.status = "Queued"
            self.q.put(slot)

    def run(self):
        while True:
            slot = self.q.get()
            rt = slot.rt
            try:
                if rt.want:
                    self._launch(slot)
            except Exception as e:
                rt.fails += 1
                rt.status = f"Error: {e}"
                if slot.auto_rejoin and rt.fails < MAX_FAILS and slot.account:
                    rt.next_attempt = time.time() + 30
                else:
                    rt.want = False
            finally:
                rt.queued = False

    def _launch(self, slot):
        rt = slot.rt
        if not slot.account:
            raise RuntimeError("not logged in")
        place, code = parse_target(self.game_link())
        if not place:
            raise RuntimeError("no game link")
        while not self.can_launch():
            if not rt.want:
                return
            rt.status = "Waiting - PC is busy"
            time.sleep(3)
        rt.status = "Launching"
        try:
            self.before_launch()
        except Exception:
            pass
        ticket = get_auth_ticket(unprotect(slot.account["cookie"]))
        before = roblox_pids()
        t0 = time.time()
        start_protocol(launch_url(ticket, place, code))
        while time.time() - t0 < 90:
            new = roblox_pids() - before
            if new:
                break
            time.sleep(0.5)
        else:
            raise RuntimeError("Roblox did not start")
        rt.pid, rt.hwnd, rt.launch_time = min(new), None, t0
        rt.log, rt.log_pos, rt.joined, rt.dc_time, rt.hung_since = None, 0, False, None, None
        rt.fails = 0
        rt.status = "Loading"
        self.on_launched(slot)
        time.sleep(self.spacing())

