import time
import threading
import json

def set_reminder(message, delay_seconds):
    """Sets a reminder after a delay."""
    def reminder():
        time.sleep(delay_seconds)
        print(f"🔔 Reminder: {message}")

    thread = threading.Thread(target=reminder)
    thread.start()
    print(f"✅ Reminder set for {delay_seconds} seconds: '{message}'")

def execute_reminders():
    """Reads ai_response.json and executes reminders dynamically."""
    try:
        with open("ai_response.json", "r") as file:
            data = json.load(file)
        
        tasks = data.get("steps", [])
        
        for task in tasks:
            if task["function"] == "set_reminder":
                message = task["input"].get("message", "No message provided")
                delay = task["input"].get("delay_seconds", 10)  # Default to 10 sec
                set_reminder(message, delay)

    except Exception as e:
        print(f"❌ Error executing reminders: {e}")

# ✅ Auto-run when executed as main
if __name__ == "__main__":
    execute_reminders()
