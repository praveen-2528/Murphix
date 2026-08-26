import os
import time
import json
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
import screen_brightness_control as sbc

### ✅ Volume Control
def _get_volume_interface():
    """Returns IAudioEndpointVolume - supports both legacy and modern pycaw."""
    speakers = AudioUtilities.GetSpeakers()
    # Modern pycaw (2024+): AudioDevice wrapper exposes .EndpointVolume directly
    if hasattr(speakers, "EndpointVolume"):
        return speakers.EndpointVolume
    # Legacy pycaw: raw IMMDevice that we must Activate ourselves
    interface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))

def get_current_volume():
    """Reads the current master volume percentage (0-100)."""
    try:
        return int(round(_get_volume_interface().GetMasterVolumeLevelScalar() * 100))
    except Exception as e:
        print(f"❌ Error reading volume: {e}")
        return None

def is_muted():
    """Returns True if the system audio is muted."""
    try:
        return bool(_get_volume_interface().GetMute())
    except Exception as e:
        print(f"❌ Error reading mute state: {e}")
        return None

def adjust_volume(volume_percentage):
    """Sets system volume to the given percentage and un-mutes if needed."""
    try:
        volume_percentage = int(volume_percentage)
        volume_percentage = max(0, min(100, volume_percentage))
        volume = _get_volume_interface()
        volume.SetMasterVolumeLevelScalar(volume_percentage / 100, None)
        # Setting the level does NOT clear the mute flag - do it explicitly,
        # otherwise the system stays silent even at higher volume.
        volume.SetMute(0, None)
        print(f"✅ System volume set to {volume_percentage}% (unmuted)")
        return f"System volume set to {volume_percentage}% and unmuted"
    except Exception as e:
        print(f"❌ Error adjusting volume: {e}")
        raise  # Propagate so callers report failure instead of fake success

### ✅ Brightness Control
def adjust_brightness(brightness_percentage):
    """Sets screen brightness."""
    try:
        brightness_percentage = int(brightness_percentage)
        sbc.set_brightness(brightness_percentage)
        print(f"✅ Screen brightness set to {brightness_percentage}%")
    except Exception as e:
        print(f"❌ Error adjusting brightness: {e}")

### ✅ Power Management
def shutdown_system():
    """Shuts down the computer."""
    os.system("shutdown /s /t 5")
    print("⚠️ System will shut down in 5 seconds.")

def restart_system():
    """Restarts the computer."""
    os.system("shutdown /r /t 5")
    print("⚠️ System will restart in 5 seconds.")

def sleep_system():
    """Puts the system to sleep."""
    os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
    print("💤 System is going to sleep.")

### ✅ Display & Window Management
def lock_screen():
    """Locks the screen."""
    os.system("rundll32.exe user32.dll,LockWorkStation")
    print("🔒 Screen locked.")

def minimize_all_windows():
    """Minimizes all open windows."""
    os.system("powershell -command '(New-Object -ComObject Shell.Application).MinimizeAll()'")
    print("📉 All windows minimized.")

def maximize_all_windows():
    """Restores minimized windows."""
    os.system("powershell -command '(New-Object -ComObject Shell.Application).UndoMinimizeAll()'")
    print("📈 All windows maximized.")

### ✅ Dynamic Execution from `ai_response.json`
