import os
import shutil

LAST_CREATED_FILE = "last_created_file.txt"  # Stores the last created file path


ROOT_DIR = os.path.dirname(os.path.abspath(__file__))  # 🔹 Root directory of the project

def create_file(file_name):
    """Creates a file in the root directory."""
    try:
        # 🔹 Ensure the file is saved in the root directory
        file_path = os.path.join(ROOT_DIR, file_name)

        # 🔹 Create an empty file
        with open(file_path, "w") as file:
            file.write("")

        print(f"✅ File '{file_path}' created successfully in the root directory.")
    except Exception as e:
        print(f"❌ Error creating file: {e}")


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
