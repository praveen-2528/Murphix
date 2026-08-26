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

