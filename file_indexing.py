import os
import json
import time
from datetime import datetime
from pathlib import Path
import mimetypes
import fitz  # PyMuPDF for PDFs
import docx
import pptx
import openpyxl
from PIL import Image
import subprocess
from tqdm import tqdm
import hashlib
from PyQt5.QtCore import QThread, pyqtSignal
from ai_interface import clean_ai_response

# Settings
BASE_DIR = os.path.expanduser("~")  # Use user's home directory
OUTPUT_FILE = "file_summary.json"
PROGRESS_FILE = "file_indexing_progress.json"
SAFE_MODE_MAX_SIZE = 50 * 1024 * 1024  # 50MB
ALLOWED_EXTENSIONS = {
    # Text files
    ".txt", ".md", ".rst", ".log",
    # Code files
    ".py", ".java", ".cpp", ".c", ".js", ".ts", ".html", ".css", ".json", ".xml", ".yaml", ".yml",
    # Office files
    ".docx", ".xlsx", ".pptx", ".pdf",
    # Images
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp",
    # Data files
    ".csv", ".sql", ".db"
}

# Skip folders
SKIP_FOLDERS = {
    "AppData", "ProgramData", "Program Files", "Program Files (x86)",
    "__pycache__", "node_modules", ".git", ".svn", "venv", "env",
    "Library", "System", "Windows", "Program Files", "Program Files (x86)"
}

# AI Model settings
AI_MODEL = "gemma3:latest"  # Use the same model as the AI interface

def is_hidden_or_dot_folder(path):
    parts = Path(path).parts
    return any(p.startswith('.') or p in SKIP_FOLDERS for p in parts)

def get_file_summary(file_path, ext):
    try:
        ext = ext.lower()
        content = ""
        
        # Read file content based on type
        if ext in {".txt", ".md", ".rst", ".log", ".py", ".java", ".cpp", ".c", ".js", ".ts", ".html", ".css", ".json", ".xml", ".yaml", ".yml", ".csv", ".sql"}:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(1000)  # Read less content for faster processing
        elif ext == ".pdf":
            doc = fitz.open(file_path)
            content = doc[0].get_text()[:1000]  # Read only first page
            doc.close()
        elif ext == ".docx":
            doc = docx.Document(file_path)
            content = "\n".join(p.text for p in doc.paragraphs[:10])  # Read first 10 paragraphs
        elif ext == ".pptx":
            ppt = pptx.Presentation(file_path)
            content = "\n".join(shape.text for slide in ppt.slides[:2] for shape in slide.shapes if hasattr(shape, "text"))  # Read first 2 slides
        elif ext == ".xlsx":
            wb = openpyxl.load_workbook(file_path, read_only=True)
            sheet = wb.active
            content = "\n".join(str(cell.value) for row in list(sheet.iter_rows())[:10] for cell in row if cell.value)  # Read first 10 rows
        elif ext in {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}:
            return query_gemma_vision(file_path)
        else:
            return "Unsupported content format", "Unlabeled"
            
        return query_gemma_text(content)
    except Exception as e:
        return f"Error reading file: {e}", "Unlabeled"

def query_gemma_text(text):
    try:
        prompt = f"""Analyze this content and provide a brief summary and label.\nContent: {text}\nReturn JSON with 'summary' (max 100 words) and 'label' (single word category)."""
        result = subprocess.run(
            ["ollama", "run", AI_MODEL, prompt],
            capture_output=True,
            text=True,
            encoding='utf-8',
            timeout=30  # Reduced timeout
        )
        parsed = clean_ai_response(result.stdout.strip())
        if not parsed:
            return "Gemma error: Invalid JSON output", "Unlabeled"
        return parsed.get("summary", ""), parsed.get("label", "Unlabeled")
    except Exception as e:
        return f"Gemma error: {e}", "Unlabeled"

def query_gemma_vision(image_path):
    try:
        prompt = "Briefly describe this image and give a single-word category label."
        result = subprocess.run(
            ["ollama", "run", AI_MODEL, "--image", str(image_path), prompt],
            capture_output=True,
            text=True,
            encoding='utf-8',
            timeout=30  # Reduced timeout
        )
        parsed = clean_ai_response(result.stdout.strip())
        if not parsed:
            return "Gemma error: Invalid JSON output", "Image"
        return parsed.get("summary", ""), parsed.get("label", "Image")
    except Exception as e:
        return f"Gemma error: {e}", "Image"

def get_metadata(path):
    stats = os.stat(path)
    return {
        "created": datetime.fromtimestamp(stats.st_ctime).isoformat(),
        "modified": datetime.fromtimestamp(stats.st_mtime).isoformat(),
        "last_accessed": datetime.fromtimestamp(stats.st_atime).isoformat(),
        "size_bytes": stats.st_size,
        "size_human": f"{stats.st_size / 1024:.1f} KB" if stats.st_size < 1024 * 1024 else f"{stats.st_size / (1024 * 1024):.1f} MB"
    }

def scan_files(base_dir):
    print(f"Starting scan in directory: {base_dir}")
    collected = []
    try:
        for root, dirs, files in os.walk(base_dir):
            # Skip hidden and system folders
            dirs[:] = [d for d in dirs if not is_hidden_or_dot_folder(os.path.join(root, d))]
            
            for file in files:
                full_path = os.path.join(root, file)
                ext = os.path.splitext(file)[1].lower()
                
                # Skip if not in allowed extensions or in hidden folder
                if ext not in ALLOWED_EXTENSIONS or is_hidden_or_dot_folder(full_path):
                    continue
                    
                try:
                    # Skip large files
                    if os.path.getsize(full_path) > SAFE_MODE_MAX_SIZE:
                        continue
                    collected.append(full_path)
                except Exception as e:
                    print(f"Error accessing file {full_path}: {e}")
                    continue
                    
        print(f"Found {len(collected)} files to process")
        return collected
    except Exception as e:
        print(f"Error scanning directory: {e}")
        return []

def calculate_file_hash(file_path):
    """Calculate MD5 hash of file's first 1MB to detect changes"""
    try:
        with open(file_path, 'rb') as f:
            return hashlib.md5(f.read(1024 * 1024)).hexdigest()
    except Exception:
        return None

def load_progress():
    """Load progress from the progress file"""
    if os.path.exists(PROGRESS_FILE):
        try:
            with open(PROGRESS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {"scanned_files": {}, "last_run": None}
    return {"scanned_files": {}, "last_run": None}

def save_progress(progress):
    """Save progress to the progress file"""
    with open(PROGRESS_FILE, 'w', encoding='utf-8') as f:
        json.dump(progress, f, indent=2)

def load_existing_results():
    """Load existing results from the output file"""
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return []
    return []

class FileIndexerThread(QThread):
    progress_updated = pyqtSignal(dict)
    indexing_complete = pyqtSignal()
    
    def __init__(self, base_dir):
        super().__init__()
        self.base_dir = base_dir
        self.is_running = True
        self.is_paused = False
        self.current_file = ""
        self.total_files = 0
        self.processed_files = 0
        self.results = []
        print(f"FileIndexerThread initialized with base_dir: {base_dir}")
        
    def run(self):
        print("Starting file indexing thread")
        try:
            # Load existing progress and results
            progress = load_progress()
            existing_results = load_existing_results()
            existing_files = {result["path"]: result for result in existing_results}
            print(f"Loaded {len(existing_results)} existing results")
            
            # Scan for all files
            all_files = scan_files(self.base_dir)
            new_files = []
            
            # Emit progress update after scanning all files
            self.progress_updated.emit({
                'progress': 0.0,
                'current_file': 'Checking for new/modified files...',
                'processed_files': 0,
                'total_files': len(all_files)
            })
            
            # Check for new or modified files
            for idx, file in enumerate(all_files):
                if not self.is_running:
                    break
                    
                while self.is_paused:
                    time.sleep(0.5)
                    if not self.is_running:
                        break
                
                file_hash = calculate_file_hash(file)
                if file not in progress["scanned_files"] or progress["scanned_files"][file] != file_hash:
                    new_files.append(file)
                    progress["scanned_files"][file] = file_hash
                
                # Emit periodic progress updates during hash checking
                if idx % 100 == 0 or idx == len(all_files) - 1:
                    self.progress_updated.emit({
                        'progress': idx / max(1, len(all_files)),
                        'current_file': file,
                        'processed_files': idx + 1,
                        'total_files': len(all_files)
                    })
            
            print(f"Found {len(new_files)} new or modified files to process")
            
            if not new_files:
                print("No new or modified files to process")
                self.progress_updated.emit({
                    'progress': 1.0,
                    'current_file': 'No new files to process',
                    'processed_files': 0,
                    'total_files': 0
                })
                self.indexing_complete.emit()
                return
                
            self.total_files = len(new_files)
            self.results = existing_results.copy()
            
            # Send initial status
            self.progress_updated.emit({
                'progress': 0,
                'current_file': 'Starting...',
                'processed_files': 0,
                'total_files': self.total_files
            })
            
            # Process files
            for i, file in enumerate(new_files):
                if not self.is_running:
                    break
                    
                while self.is_paused:
                    time.sleep(0.5)
                    if not self.is_running:
                        break
                
                self.current_file = file
                ext = os.path.splitext(file)[1].lower()
                
                try:
                    print(f"Processing file {i+1}/{self.total_files}: {file}")
                    metadata = get_metadata(file)
                    summary, label = get_file_summary(file, ext)
                    
                    file_info = {
                        "path": file,
                        "name": os.path.basename(file),
                        "type": ext,
                        "metadata": metadata,
                        "summary": summary,
                        "label": label
                    }
                    
                    # Update existing results
                    if file in existing_files:
                        existing_files[file].update(file_info)
                    else:
                        self.results.append(file_info)
                    
                    # Save progress periodically
                    if i % 10 == 0:  # Save every 10 files
                        save_progress(progress)
                        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
                            json.dump(self.results, f, indent=2)
                    
                    # Update progress
                    self.processed_files = i + 1
                    progress_ratio = self.processed_files / self.total_files
                    
                    # Emit progress update
                    status_update = {
                        'progress': progress_ratio,
                        'current_file': file,
                        'processed_files': self.processed_files,
                        'total_files': self.total_files
                    }
                    print(f"Emitting progress update: {status_update}")
                    self.progress_updated.emit(status_update)
                    
                    # Small delay to allow UI updates
                    time.sleep(0.01)
                    
                except Exception as e:
                    print(f"Error processing file {file}: {e}")
                    continue
            
            # Save final results
            save_progress(progress)
            with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.results, f, indent=2)
            
            print("File indexing completed successfully")
            self.indexing_complete.emit()
            
        except Exception as e:
            print(f"Error in file indexing thread: {e}")
            self.indexing_complete.emit()

if __name__ == "__main__":
    main()
