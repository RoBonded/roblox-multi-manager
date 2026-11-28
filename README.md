<div align="center">

<img src="docs/icon.png" width="96" alt="icon">

# Roblox Multi Manager

**Run all your Roblox alts in one window. Log in once, join a game with every account, play any of them big, and let it rejoin by itself.**

Windows 10 / 11 · Free & open source · MIT license

[**⬇ Download the latest version**](../../releases/latest) · [**🌐 Website**](https://robonded.github.io/roblox-multi-manager/)

<img src="docs/main.png" alt="Roblox Multi Manager">

</div>

---

## What it does

| | |
|---|---|
| 🪟 **Many Roblox at once** | Pick how many windows you want (1–40). Each runs its own account, side by side in one page. |
| 🎮 **Play any of them** | Click a window (or press **Big**) and play normally: walk, jump, camera, chat. The others keep running. |
| 🔗 **One game link for all** | Paste a game link, private-server link or place ID. The app shows the game's icon, name and live player count. |
| 🔁 **Auto-rejoin** | If a window crashes, closes, disconnects or freezes, it rejoins on its own. |
| 📊 **PC stats** | CPU / RAM / GPU rings, RAM and video memory used by Roblox, and how many more windows your PC can fit. |
| 🛡 **PC protection** | New windows wait when RAM is high. An optional emergency close stops your PC from locking up. |
| ⚠️ **Risk estimate** | A live score for "Roblox problems" and "PC crash", with the reasons behind it. |
| ⚙️ **Settings** | Low graphics, mute, FPS limit, lower priority for background windows, anti-AFK, auto-join on start, global hotkeys. |
| 🔒 **Safe logins** | You log in on the real roblox.com page. Logins are stored encrypted with Windows (DPAPI) on your PC only. |

<p align="center">
  <img src="docs/big-view.png" width="49%" alt="Big view">
  <img src="docs/settings.png" width="40%" alt="Settings">
</p>

## Download & start

1. Go to [**Releases**](../../releases/latest) and download `RobloxMultiManager-windows.zip`.
2. Unzip it anywhere (for example `Documents\Roblox Multi Manager`).
3. Close every Roblox window, then open **`RobloxMultiManager.exe`**.
4. Optional: **⚙ Settings → Desktop shortcut** to get an icon on your desktop.

> Windows SmartScreen may say "Windows protected your PC" because the app isn't code-signed.
> Click **More info → Run anyway**, or build it yourself from the source (below).

## How to use

1. **Roblox windows:** set how many with **− / +**.
2. **Game:** paste the game link in the sidebar.
3. **Log in:** click **Add account** on each window and log in on the Roblox page that opens. It closes by itself once you're in. Use a different account per window.
4. **Join all.** Windows open one by one and appear inside their cards.
5. **Play:** click a window or press **Big** (⤢). **Back to grid** shows them all again.

### Hotkeys (work while you're playing)

| Keys | What it does |
|---|---|
| `Ctrl` + `Alt` + `1` … `9` | Jump to that window (make it big + focus it) |
| `Ctrl` + `Alt` + `G` | Back to the grid |

### Each window's ⋯ menu

Rejoin · Pop out as its own window · Auto-rejoin on/off · Switch account · Remove account · Close Roblox

## Settings

| Setting | What it does |
|---|---|
| Low graphics | Lowest quality in every window (big FPS / RAM saving) |
| Mute Roblox | Volume 0 |
| FPS limit | Caps FPS (30 is plenty for AFK windows) |
| Lower priority for background windows | The window you're playing stays smooth |
| Anti-AFK | While you're away from the PC, each idle window jumps once every N minutes so Roblox doesn't kick it after 20 min |
| Join all when the manager opens | Hands-free start |
| Delay between launches | Slower = lighter on your PC |
| Protect my PC | New windows wait when RAM is above the limit |
| Emergency close | If RAM stays critical for 15 s, close the newest window you aren't playing |
| Global hotkeys | `Ctrl+Alt+1-9`, `Ctrl+Alt+G` |
| Restore my normal Roblox settings | Puts your own graphics / volume / FPS back when the manager closes |

Graphics, FPS and volume are stored by Roblox in one shared file, so they also affect your normal Roblox while the manager runs. That's why they're restored on exit.

## FAQ

**A second window closes the first one.**
Close *all* Roblox windows (check the tray and Task Manager), then restart the manager. It has to start before Roblox to allow multiple windows.

**I can't control a window.**
Click inside it first. If a game still ignores input, use **⋯ → Pop out** to turn it back into a normal window.

**"Login expired".**
Click **⋯ → Switch account** and log in again.

**Where are my accounts stored?**
In `accounts.json` next to the app, encrypted with your Windows user. It doesn't work on another PC or user. **Never share this file.**

**Does it inject anything or use exploits?**
No. It only starts the normal Roblox client the same way the website does, moves its windows, and reads Roblox's own log files to spot disconnects.

## ⚠️ Read this

- **Use at your own risk.** Running alt accounts and automation (like anti-AFK) can go against [Roblox's Terms of Use](https://en.help.roblox.com/hc/en-us/articles/115004647846). Accounts can be warned or banned. Use accounts you're OK losing. The risk score is an *estimate* from your setup, not an official number.
- **Only download from this repository's Releases page.** Fake copies of account managers are a common way to steal Roblox logins.
- This project is **not affiliated with, endorsed by, or connected to Roblox Corporation.** "Roblox" is a trademark of Roblox Corporation.

## Run from source

Needs Python 3.11+ on Windows.

```powershell
git clone https://github.com/RoBonded/roblox-multi-manager.git
cd roblox-multi-manager
pip install -r requirements.txt
python roblox_manager.py
```

Build the `.exe` yourself:

```powershell
.\build.bat
```

The app ends up in `dist\RobloxMultiManager\`.

### Project layout

| File | What's in it |
|---|---|
| `roblox_manager.py` | The window: sidebar, cards, settings, hotkeys |
| `core.py` | Logins, launching, multi-instance, auto-rejoin detection, GPU counters |
| `extras.py` | Roblox settings file, risk estimates, anti-AFK, desktop shortcut, icon writer |

Releases are built automatically by GitHub Actions when a `v*` tag is pushed (`.github/workflows/release.yml`).

## License

[MIT](LICENSE). Free to use, change and share.
