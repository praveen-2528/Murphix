import pyperclip
import json

### ✅ Clipboard Operations
def copy_to_clipboard(text):
    """Copies text to clipboard."""
    pyperclip.copy(text)
    print(f"✅ Copied to clipboard: {text}")

def paste_from_clipboard():
    """Pastes text from clipboard."""
    text = pyperclip.paste()
    print(f"✅ Pasted from clipboard: {text}")
    return text

### ✅ Dynamic Execution from `ai_response.json`
def execute_clipboard_tasks():
    """Reads `ai_response.json` and executes clipboard tasks."""
    try:
        with open("ai_response.json", "r") as file:
            data = json.load(file)

        tasks = data.get("steps", [])

        for task in tasks:
            func = task["function"]
            params = task.get("input", {})

            if func == "copy_to_clipboard":
                copy_to_clipboard(params.get("text", ""))
            elif func == "paste_from_clipboard":
                paste_from_clipboard()
            else:
                print(f"⚠️ Unknown function: {func}")

    except Exception as e:
        print(f"❌ Error executing clipboard tasks: {e}")

# ✅ Auto-run when executed as main
if __name__ == "__main__":
    execute_clipboard_tasks()
