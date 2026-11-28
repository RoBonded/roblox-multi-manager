"""
Extras: Roblox client settings (graphics / FPS / volume), .ico writer, desktop shortcut,
anti-AFK, background priority, and the risk estimates.
"""
import ctypes
import json
import os
import re
import struct
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

import psutil

from core import APP_DIR, FROZEN
BASIC_SETTINGS = Path(os.environ["LOCALAPPDATA"]) / "Roblox" / "GlobalBasicSettings_13.xml"
BACKUP_FILE = APP_DIR / "roblox_settings_backup.json"

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

DEFAULT_SETTINGS = {
    "low_graphics": False,    # lowest graphics quality in every window
    "mute": False,            # Roblox volume 0
    "fps_cap": 0,             # 0 = leave Roblox's own setting
    "bg_priority": True,      # windows you're not playing get lower CPU priority
    "anti_afk": False,        # jump in idle windows every N minutes (stops the 20-min kick)
    "afk_minutes": 15,
    "auto_join": False,       # join all when the manager opens
    "launch_delay": 8,        # seconds between launches
    "guard": True,            # PC protection
    "guard_ram": 90,          # don't open new windows above this RAM %
    "guard_kill": False,      # close the newest background window if the PC is about to run out of RAM
    "hotkeys": True,          # Ctrl+Alt+1..9 / Ctrl+Alt+G
    "restore_on_exit": True,  # put your normal Roblox settings back when the manager closes
}

# --------------------------------------------------------------------------- Roblox settings file

_TAGS = {"quality": ("GraphicsQualityLevel", "SavedQualityLevel"), "volume": ("MasterVolume",),
         "fps": ("FramerateCap",)}


def _read_values(text, names):
    out = {}
    for n in names:
        m = re.search(rf'<(\w+) name="{n}">([^<]*)</\1>', text)
        if m:
            out[n] = m.group(2)
    return out


def _write_values(text, values):
    for n, v in values.items():
        text = re.sub(rf'(<(\w+) name="{n}">)[^<]*(</\2>)', lambda m: f"{m.group(1)}{v}{m.group(3)}", text)
    return text


def apply_roblox_settings(settings):
    """Write graphics / FPS / volume into Roblox's shared settings file before a launch.
    The first time, your current values are backed up so they can be restored."""
    if not BASIC_SETTINGS.exists():
        return
    want = {}
    if settings.get("low_graphics"):
        want.update({"GraphicsQualityLevel": "1", "SavedQualityLevel": "1"})
    if settings.get("mute"):
        want["MasterVolume"] = "0"
    if settings.get("fps_cap"):
        want["FramerateCap"] = str(int(settings["fps_cap"]))
    if not want:
        return
    text = BASIC_SETTINGS.read_text(encoding="utf-8", errors="ignore")
    if not BACKUP_FILE.exists():
        BACKUP_FILE.write_text(json.dumps(_read_values(text, [n for t in _TAGS.values() for n in t])))
    BASIC_SETTINGS.write_text(_write_values(text, want), encoding="utf-8")


def restore_roblox_settings():
    if not (BACKUP_FILE.exists() and BASIC_SETTINGS.exists()):
        return
    if any(p.info["name"] == "RobloxPlayerBeta.exe" for p in psutil.process_iter(["name"])):
        return  # Roblox rewrites the file when it closes; restore next time instead
    values = json.loads(BACKUP_FILE.read_text())
    text = BASIC_SETTINGS.read_text(encoding="utf-8", errors="ignore")
    BASIC_SETTINGS.write_text(_write_values(text, values), encoding="utf-8")
    BACKUP_FILE.unlink()

# --------------------------------------------------------------------------- icon + shortcut


def write_ico(path, pngs):
    """pngs: list of (size, png_bytes). Writes a multi-size .ico (PNG-compressed entries)."""
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries, blobs = b"", b""
    for size, data in pngs:
        s = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", s, s, 0, 0, 1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    Path(path).write_bytes(header + entries + blobs)


def desktop_dir():
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf)  # CSIDL_DESKTOPDIRECTORY
    return Path(buf.value)


def create_desktop_shortcut(icon_path, name="Roblox Multi Manager"):
    """Desktop shortcut that starts the manager without a console window."""
    lnk = desktop_dir() / f"{name}.lnk"
    if FROZEN:  # the .exe
        target, args = Path(sys.executable), ""
    else:       # from source: pythonw = no console window
        target = Path(sys.executable).with_name("pythonw.exe")
        if not target.exists():
            target = Path(sys.executable)
        args = f'"{APP_DIR / "roblox_manager.py"}"'
    ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK);"
          "$s.TargetPath=$env:TGT;$s.Arguments=$env:ARG;$s.WorkingDirectory=$env:WD;"
          "$s.IconLocation=$env:ICO+',0';$s.Description='Run every Roblox alt in one place';$s.Save()")
    env = dict(os.environ, LNK=str(lnk), TGT=str(target), ARG=args, WD=str(APP_DIR), ICO=str(icon_path))
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, check=True,
                   creationflags=0x08000000)  # no console flash
    return lnk


def set_app_id():
    """So Windows shows our icon in the taskbar instead of Python's."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("RobloxMultiManager.App")
    except Exception:
        pass

# --------------------------------------------------------------------------- input / focus


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def idle_seconds():
    lii = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
    user32.GetLastInputInfo(ctypes.byref(lii))
    return (kernel32.GetTickCount() - lii.dwTime) / 1000.0


def force_foreground(hwnd):
    user32.keybd_event(0x12, 0, 0, 0)  # Alt tap: lets Windows accept the focus change
    user32.keybd_event(0x12, 0, 2, 0)
    user32.SetForegroundWindow(hwnd)
    return user32.GetForegroundWindow() == hwnd


def anti_afk_pulse(hwnds):
    """Briefly focus each idle Roblox window and tap Space (jump), then give focus back.
    A key is only sent if that Roblox window really is the active one, never to another app."""
    if not hwnds:
        return 0
    back = user32.GetForegroundWindow()
    done = 0
    for h in hwnds:
        if not user32.IsWindow(h):
            continue
        if force_foreground(h):
            time.sleep(0.15)
            if user32.GetForegroundWindow() == h:
                user32.keybd_event(0x20, 0, 0, 0)
                time.sleep(0.06)
                user32.keybd_event(0x20, 0, 2, 0)
                done += 1
            time.sleep(0.1)
    if back and user32.IsWindow(back):
        force_foreground(back)
    return done


def set_priority(pid, low):
    try:
        p = psutil.Process(pid)
        want = psutil.BELOW_NORMAL_PRIORITY_CLASS if low else psutil.NORMAL_PRIORITY_CLASS
        if p.nice() != want:
            p.nice(want)
    except psutil.Error:
        pass

# --------------------------------------------------------------------------- risk estimates


def level(pct):
    if pct < 25:
        return "Low"
    if pct < 50:
        return "Medium"
    if pct < 75:
        return "High"
    return "Very high"


def roblox_risk(running, accounts_created, settings, rejoins_last_hour):
    """Rough 0-100 estimate of how likely Roblox flags / kicks / bans these accounts.
    It only adds up known risk signals - it is NOT an official number."""
    factors = []
    if running:
        factors.append((5, "Running several Roblox clients"))
    if running > 1:
        factors.append((min(25, (running - 1) * 3), f"{running} accounts online at once"))
    new = sum(1 for days in accounts_created if days is not None and days < 14)
    if new:
        factors.append((min(20, new * 7), f"{new} account(s) younger than 2 weeks"))
    if settings.get("anti_afk"):
        factors.append((12, "Anti-AFK is on (automated input)"))
    if rejoins_last_hour:
        factors.append((min(20, rejoins_last_hour * 3), f"{rejoins_last_hour} auto-rejoin(s) in the last hour"))
    if settings.get("launch_delay", 8) < 5:
        factors.append((6, "Launching accounts very fast"))
    total = min(95, sum(f[0] for f in factors))
    return total, sorted(factors, reverse=True)


def pc_risk(cpu, ram, gpu, room):
    """0-100 estimate of the PC freezing / crashing from load."""
    def score(v, start):
        return max(0.0, min(100.0, (v - start) / (100 - start) * 100))
    factors = [(score(ram, 65), f"RAM {ram:.0f}% used"), (score(cpu, 75) * 0.8, f"CPU {cpu:.0f}%"),
               (score(gpu, 80) * 0.7, f"GPU {gpu:.0f}%")]
    if room == 0:
        factors.append((60, "No RAM left for another window"))
    total = min(99, max(f[0] for f in factors))
    return int(total), sorted([f for f in factors if f[0] > 0], reverse=True)
