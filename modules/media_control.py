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
def execute_media_commands():
    """Reads `ai_response.json` and executes media-related tasks."""
    try:
        with open("ai_response.json", "r") as file:
            data = json.load(file)

        tasks = data.get("steps", [])

        for task in tasks:
            func = task["function"]

            if func == "play_pause":
                play_pause()
            elif func == "next_track":
                next_track()
            elif func == "previous_track":
                previous_track()
            else:
                print(f"⚠️ Unknown function: {func}")

    except Exception as e:
        print(f"❌ Error executing media commands: {e}")

# ✅ Auto-run when executed as main
if __name__ == "__main__":
    execute_media_commands()
