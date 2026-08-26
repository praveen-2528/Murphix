"""
Murphix Window & App Control
============================
Let the agent open/close apps, manage processes, take screenshots,
change wallpaper, and report battery/storage - all local Windows ops.
"""

import os
import time
import ctypes
import subprocess
from datetime import datetime

import psutil

# Processes we must never touch
PROTECTED = {
    "system", "idle", "csrss", "winlogon", "smss", "services", "lsass",
    "svchost", "wininit", "explorer", "dwm", "fontdrvhost", "sihost",
    "taskhostw", "conhost", "python", "pythonw",
}

# Friendly app name -> likely executable / start-menu search key
COMMON_APPS = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "paint": "mspaint.exe",
    "cmd": "cmd.exe",
    "terminal": "wt.exe",
    "explorer": "explorer.exe",
    "task manager": "taskmgr.exe",
    "settings": "ms-settings:",
    "chrome": "chrome.exe",
    "edge": "msedge.exe",
    "firefox": "firefox.exe",
    "vscode": "code.exe",
    "vs code": "code.exe",
    "code": "code.exe",
    "spotify": "spotify.exe",
    "discord": "discord.exe",
    "word": "winword.exe",
    "excel": "excel.exe",
    "powerpoint": "powerpnt.exe",
}


def _start_menu_dirs():
    progdata = os.environ.get("ProgramData", r"C:\ProgramData")
    appdata = os.environ.get("APPDATA", "")
    return [
        os.path.join(progdata, r"Microsoft\Windows\Start Menu\Programs"),
        os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs"),
    ]


def _find_shortcut(app_name):
    """Search Start Menu shortcuts for an app name match."""
    key = app_name.lower().replace(" ", "")
    for base in _start_menu_dirs():
        if not os.path.isdir(base):
            continue
        for root, _, files in os.walk(base):
            for f in files:
                if f.lower().endswith(".lnk"):
                    clean = f[:-4].lower().replace(" ", "")
                    if key == clean or (len(key) > 3 and key in clean):
                        return os.path.join(root, f)
    return None


def open_app(app_name):
    """Opens a desktop application by name ('chrome', 'notepad', 'word'...)."""
    try:
        name = str(app_name).strip()
        key = name.lower()
        exe = COMMON_APPS.get(key)

        # 1. Known executable
        if exe and exe.endswith(".exe"):
            try:
                subprocess.Popen([exe])
                return f"Opened {name}."
            except Exception:
                pass

        # 2. Start Menu shortcut
        lnk = _find_shortcut(name)
        if lnk:
            os.startfile(lnk)
            return f"Opened {name} ({os.path.basename(lnk)[:-4]})."

        # 3. Shell start (PATH-resolved or protocol like ms-settings:)
        target = exe if exe else name
        subprocess.Popen(f'start "" "{target}"', shell=True)
        time.sleep(0.5)
        return f"Opened {name}."
    except Exception as e:
        return f"Couldn't open '{app_name}': {e}"


def close_app(app_name):
    """Closes an application gracefully by name ('chrome', 'notepad'...)."""
    try:
        name = str(app_name).strip().lower()
        exe = COMMON_APPS.get(name, name)
        exe = exe.lower()
        if exe.endswith(".exe"):
            exe = exe[:-4]
        if exe in PROTECTED:
            return f"Refusing to close '{app_name}' - it's a protected system process."
        closed = 0
        for proc in psutil.process_iter(["pid", "name"]):
            pname = (proc.info["name"] or "").lower()
            if pname.startswith(exe):
                try:
                    proc.terminate()
                    closed += 1
                except Exception:
                    pass
        if closed:
            return f"Closed {closed} {name} window(s)/process(es)."
        return f"No running app matches '{app_name}'."
    except Exception as e:
        return f"Error closing app: {e}"


def list_running_apps():
    """Lists user applications currently running (with memory usage)."""
    try:
        seen = {}
        for proc in psutil.process_iter(["name", "memory_info"]):
            pname = (proc.info["name"] or "").lower()
            if not pname or pname.startswith(("ntuser", "$")):
                continue
            base = pname[:-4] if pname.endswith(".exe") else pname
            if base in PROTECTED or base.endswith(("host", "service")):
                continue
            try:
                mem = proc.info["memory_info"].rss / (1024 * 1024)
            except Exception:
                mem = 0
            seen[base] = seen.get(base, 0) + mem
        apps = sorted(seen.items(), key=lambda kv: -kv[1])[:20]
        if not apps:
            return "Couldn't read running apps."
        lines = ["Running apps (by memory):"]
        for name, mem in apps:
            lines.append(f"  - {name}  ({mem:.0f} MB)")
        return "\n".join(lines)
    except Exception as e:
        return f"Error listing apps: {e}"


def kill_process(pid_or_name):
    """Force-kills a process by PID or name (protected system processes refused)."""
    try:
        target = str(pid_or_name).strip()
        killed = 0
        if target.isdigit():
            pid = int(target)
            proc = psutil.Process(pid)
            if proc.name().lower().replace(".exe", "") in PROTECTED:
                return f"Refusing to kill PID {pid} ({proc.name()}) - protected system process."
            proc.kill()
            return f"Killed PID {pid} ({proc.name()})."
        exe = COMMON_APPS.get(target, target).lower().replace(".exe", "")
        if exe in PROTECTED:
            return f"Refusing to kill '{target}' - protected system process."
        for proc in psutil.process_iter(["pid", "name"]):
            pname = (proc.info["name"] or "").lower()
            if pname.startswith(exe):
                try:
                    proc.kill()
                    killed += 1
                except Exception:
                    pass
        return f"Force-killed {killed} process(es) matching '{target}'." if killed else f"No process matches '{target}'."
    except Exception as e:
        return f"Error killing process: {e}"


def take_screenshot(save_path=None):
    """Takes a full-screen screenshot, saves to Desktop (timestamped) or given path."""
    try:
        from PIL import ImageGrab
        if save_path:
            out = fm_resolve_save(save_path)
        else:
            desktop = os.path.join(os.path.expanduser("~"), "Desktop")
            out = os.path.join(desktop, f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        img = ImageGrab.grab()
        img.save(out)
        print(f"📸 Screenshot saved: {out}")
        return f"Screenshot saved: {out}"
    except Exception as e:
        return f"Error taking screenshot: {e}"


def fm_resolve_save(save_path):
    """Internal: resolve a save path (absolute or Desktop-relative)."""
    p = os.path.expanduser(str(save_path).strip().strip('"'))
    if not os.path.isabs(p):
        p = os.path.join(os.path.join(os.path.expanduser("~"), "Desktop"), p)
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    return p


def set_wallpaper(image_path):
    """Sets the desktop wallpaper to an image file."""
    try:
        p = fm_resolve_save(image_path)
        if not os.path.exists(p):
            hit_ok = False
            from modules.file_management import find_file_by_name
            hit = find_file_by_name(os.path.basename(p))
            if hit:
                p = hit
                hit_ok = True
            if not hit_ok and not os.path.exists(p):
                return f"Image not found: {p}"
        SPI_SETDESKWALLPAPER = 20
        result = ctypes.windll.user32.SystemParametersInfoW(SPI_SETDESKWALLPAPER, 0, p, 3)
        if result:
            return f"Wallpaper set to {os.path.basename(p)}."
        return "Windows refused the wallpaper change."
    except Exception as e:
        return f"Error setting wallpaper: {e}"


def battery_status():
    """Reports battery percentage, charging state and time remaining."""
    try:
        bat = psutil.sensors_battery()
        if bat is None:
            return "No battery detected (desktop PC?)."
        state = "charging" if bat.power_plugged else "on battery"
        mins = getattr(bat, "secsleft", psutil.POWER_TIME_UNLIMITED)
        time_str = ""
        if mins not in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN) and mins > 0:
            time_str = f", about {int(mins // 60)}h {int(mins % 60)}m left"
        return f"Battery: {round(bat.percent)}% ({state}{time_str})."
    except Exception as e:
        return f"Error reading battery: {e}"


def storage_info(drive=None):
    """Reports free/total space for one drive or all drives."""
    try:
        import string
        lines = []
        if drive:
            letters = [drive.strip().upper().rstrip(":\\")[:1]]
        else:
            letters = [d for d in string.ascii_uppercase
                       if os.path.exists(f"{d}:\\")]
        for letter in letters:
            root = f"{letter}:\\"
            try:
                total, used, free = __import__("shutil").disk_usage(root)
                lines.append(
                    f"{letter}:  {free / (1024**3):.0f} GB free of {total / (1024**3):.0f} GB "
                    f"({used / total * 100:.0f}% used)"
                )
            except Exception:
                continue
        return "\n".join(lines) if lines else f"No drive '{drive}' found."
    except Exception as e:
        return f"Error reading storage: {e}"


def empty_recycle_bin():
    """Empties the Windows Recycle Bin."""
    try:
        result = subprocess.run(
            ["powershell", "-Command", "Clear-RecycleBin -Force -ErrorAction SilentlyContinue"],
            capture_output=True, timeout=60,
        )
        return "Recycle Bin emptied."
    except Exception as e:
        return f"Error emptying recycle bin: {e}"


def toggle_mute():
    """Toggles the system mute state."""
    try:
        from modules.system_settings import _get_volume_interface
        vol = _get_volume_interface()
        new_state = not bool(vol.GetMute())
        vol.SetMute(1 if new_state else 0, None)
        return "Muted." if new_state else "Unmuted."
    except Exception as e:
        return f"Error toggling mute: {e}"
