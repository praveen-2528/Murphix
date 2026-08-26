import keyboard
import json

### ✅ Media Controls
def play_pause():
    """Toggles play/pause."""
    try:
        keyboard.press_and_release("play/pause media")
        print("▶️ Play/Pause toggled.")
    except Exception as e:
        print(f"❌ Error toggling Play/Pause: {e}")

def next_track():
    """Skips to next track."""
    try:
        keyboard.press_and_release("next track")
        print("⏭️ Next track.")
    except Exception as e:
        print(f"❌ Error skipping track: {e}")

def previous_track():
    """Goes to previous track."""
    try:
        keyboard.press_and_release("previous track")
        print("⏮️ Previous track.")
    except Exception as e:
        print(f"❌ Error going to previous track: {e}")

### ✅ Dynamic Execution from `ai_response.json`
