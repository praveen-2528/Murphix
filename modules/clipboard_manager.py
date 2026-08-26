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
