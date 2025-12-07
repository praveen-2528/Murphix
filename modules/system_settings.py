import os
import time
import json
from ctypes import cast, POINTER
from comtypes import CLSCTX_ALL
from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
import screen_brightness_control as sbc

### ✅ Volume Control
def adjust_volume(volume_percentage):
    """Sets system volume to the given percentage."""
    try:
        volume_percentage = int(volume_percentage)
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        volume.SetMasterVolumeLevelScalar(volume_percentage / 100, None)
        print(f"✅ System volume set to {volume_percentage}%")
    except Exception as e:
        print(f"❌ Error adjusting volume: {e}")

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
def execute_system_commands():
    """Reads `ai_response.json` and executes system-related tasks."""
    try:
        with open("ai_response.json", "r") as file:
            data = json.load(file)
        
        tasks = data.get("steps", [])

        for task in tasks:
            func = task["function"]
            params = task.get("input", {})

            if func == "adjust_volume":
                adjust_volume(params.get("volume_percentage", 50))  # Default: 50%
            elif func == "adjust_brightness":
                adjust_brightness(params.get("brightness_percentage", 70))  # Default: 70%
            elif func == "shutdown_system":
                shutdown_system()
            elif func == "restart_system":
                restart_system()
            elif func == "sleep_system":
                sleep_system()
            elif func == "lock_screen":
                lock_screen()
            elif func == "minimize_all_windows":
                minimize_all_windows()
            elif func == "maximize_all_windows":
                maximize_all_windows()
            else:
                print(f"⚠️ Unknown function: {func}")

    except Exception as e:
        print(f"❌ Error executing system commands: {e}")

# ✅ Auto-run when executed as main
if __name__ == "__main__":
    execute_system_commands()
