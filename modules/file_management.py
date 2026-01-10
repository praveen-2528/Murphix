import os
import shutil

LAST_CREATED_FILE = "last_created_file.txt"  # Stores the last created file path

# Default path for file creation (Desktop)
DEFAULT_PATH = os.path.join(os.path.expanduser("~"), "Desktop")

def create_file(file_name, path=None):
    """Creates a file. If path is not provided, creates on Desktop."""
    try:
        # Use provided path or default to Desktop
        if path:
            # Handle common path shortcuts
            if path.lower() in ["desktop", "~/desktop"]:
                target_dir = os.path.join(os.path.expanduser("~"), "Desktop")
            elif path.lower() in ["documents", "~/documents"]:
                target_dir = os.path.join(os.path.expanduser("~"), "Documents")
            elif path.lower() in ["downloads", "~/downloads"]:
                target_dir = os.path.join(os.path.expanduser("~"), "Downloads")
            else:
                target_dir = path
        else:
            target_dir = DEFAULT_PATH
        
        # Ensure directory exists
        if not os.path.exists(target_dir):
            os.makedirs(target_dir)
        
        file_path = os.path.join(target_dir, file_name)
        
        # Create the file
        with open(file_path, "w") as file:
            file.write("")
        
        # Save as last created file
        with open(LAST_CREATED_FILE, "w") as f:
            f.write(file_path)
        
        print(f"✅ File '{file_name}' created at {file_path}")
        return f"File created: {file_path}"
    except Exception as e:
        print(f"❌ Error creating file: {e}")
        return f"Error: {e}"


### ✅ File Deletion
def delete_file(file_path):
    """Deletes a file if it exists."""
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            print(f"✅ File '{file_path}' deleted successfully.")
        else:
            print(f"⚠️ File '{file_path}' not found.")
    except Exception as e:
        print(f"❌ Error deleting file: {e}")

### ✅ File Copying
def copy_file(source, destination):
    """Copies a file to a new location."""
    try:
        shutil.copy(source, destination)
        print(f"✅ Copied '{source}' to '{destination}'")
    except Exception as e:
        print(f"❌ Error copying file: {e}")

### ✅ File Moving
def move_file(source, destination):
    """Moves a file to a new location."""
    try:
        shutil.move(source, destination)
        print(f"✅ Moved '{source}' to '{destination}'")
    except Exception as e:
        print(f"❌ Error moving file: {e}")

### ✅ File Renaming
def rename_file(old_name, new_name):
    """Renames a file."""
    try:
        os.rename(old_name, new_name)
        print(f"✅ Renamed '{old_name}' to '{new_name}'")
    except Exception as e:
        print(f"❌ Error renaming file: {e}")

### ✅ Check If File Exists
def check_file_exists(file_path):
    """Checks if a file exists."""
    if os.path.exists(file_path):
        print(f"✅ File '{file_path}' exists.")
        return True
    else:
        print(f"⚠️ File '{file_path}' does not exist.")
        return False

### ✅ Open Last Created File
def open_last_created_file():
    """Opens the last created document if it exists."""
    if not os.path.exists(LAST_CREATED_FILE):
        print("⚠️ No last created document found.")
        return
    
    with open(LAST_CREATED_FILE, "r") as f:
        file_path = f.read().strip()
    
    if os.path.exists(file_path):
        os.startfile(file_path)  # Windows command to open files
        print(f"✅ Opened last created document: {file_path}")
    else:
        print(f"⚠️ File '{file_path}' not found.")

### ✅ Open Any File
def open_file(file_path):
    """Opens any file."""
    try:
        os.startfile(file_path)
        print(f"✅ Opened file: {file_path}")
    except Exception as e:
        print(f"❌ Error opening file: {e}")
