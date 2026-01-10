"""
Murphix File Indexer
====================
Background file indexing service that scans files and generates AI summaries + tags.
Runs silently when the system is idle and user is not actively using the AI.

Storage: JSON file (file_index.json)
AI Model: gemma3:latest (via Ollama)
Max file size: 10MB
"""

import os
import json
import time
import threading
import hashlib
import subprocess
from datetime import datetime
from pathlib import Path

# Configuration
INDEX_FILE = "file_index.json"
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
OLLAMA_MODEL = "gemma3:latest"
IDLE_CHECK_INTERVAL = 30  # seconds
MIN_IDLE_TIME = 60  # seconds before starting indexing
INDEX_DELAY_SECONDS = 20  # 3 files per minute = 20 seconds between each

# File types to index
INDEXABLE_EXTENSIONS = {
    '.txt', '.pdf', '.docx', '.doc', '.xlsx', '.xls', '.pptx', '.ppt',
    '.html', '.htm', '.md', '.json', '.csv', '.xml', '.rtf',
    '.py', '.js', '.ts', '.java', '.cpp', '.c', '.h', '.css',
    '.log', '.ini', '.cfg', '.yaml', '.yml'
}

# Directories to skip
SKIP_DIRS = {
    'node_modules', '.git', '__pycache__', 'venv', '.venv', 'env',
    'AppData', 'ProgramData', 'Windows', 'Program Files', 'Program Files (x86)',
    '$Recycle.Bin', 'System Volume Information', '.cache', 'cache',
    'temp', 'tmp', 'Temp', 'Tmp'
}

# Priority directories (indexed first)
PRIORITY_DIRS = [
    os.path.expanduser("~/Desktop"),
    # Disabled during development:
    # os.path.expanduser("~/Documents"),
    # os.path.expanduser("~/Downloads"),
]

# Development mode - skip full drive scan
DEV_MODE = True  # Set to False to enable full system scan


class FileIndexer:
    def __init__(self):
        self.index = self.load_index()
        self.is_running = False
        self.is_paused = False
        self.last_activity = time.time()
        self.files_indexed = 0
        self.files_updated = 0
        self.files_skipped = 0
        self.files_removed = 0
        self.current_file = None
        self.scan_mode = "initial"  # "initial" or "incremental"
        
    def load_index(self) -> dict:
        """Load existing index from JSON file"""
        if os.path.exists(INDEX_FILE):
            try:
                with open(INDEX_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return {"files": {}, "last_scan": None, "stats": {}}
        return {"files": {}, "last_scan": None, "stats": {}}
    
    def save_index(self):
        """Save index to JSON file"""
        self.index["last_scan"] = datetime.now().isoformat()
        self.index["stats"] = {
            "total_files": len(self.index["files"]),
            "new_indexed": self.files_indexed,
            "updated": self.files_updated,
            "skipped": self.files_skipped,
            "removed": self.files_removed,
            "mode": self.scan_mode
        }
        with open(INDEX_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.index, f, indent=2, ensure_ascii=False)
    
    def get_file_hash(self, filepath: str) -> str:
        """Get MD5 hash of file for change detection"""
        try:
            with open(filepath, 'rb') as f:
                return hashlib.md5(f.read(8192)).hexdigest()  # Hash first 8KB
        except:
            return None
    
    def extract_text(self, filepath: str) -> str:
        """Extract text content from file"""
        ext = Path(filepath).suffix.lower()
        
        try:
            # Plain text files
            if ext in {'.txt', '.md', '.json', '.csv', '.xml', '.log', '.ini', '.cfg', 
                       '.yaml', '.yml', '.py', '.js', '.ts', '.java', '.cpp', '.c', '.h', '.css', '.html', '.htm'}:
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    return f.read()[:50000]  # First 50K chars
            
            # PDF files
            elif ext == '.pdf':
                try:
                    import PyPDF2
                    with open(filepath, 'rb') as f:
                        reader = PyPDF2.PdfReader(f)
                        text = ""
                        for page in reader.pages[:10]:  # First 10 pages
                            text += page.extract_text() or ""
                        return text[:50000]
                except ImportError:
                    return "[PDF - PyPDF2 not installed]"
            
            # Word documents
            elif ext in {'.docx', '.doc'}:
                try:
                    from docx import Document
                    doc = Document(filepath)
                    text = "\n".join([p.text for p in doc.paragraphs])
                    return text[:50000]
                except ImportError:
                    return "[DOCX - python-docx not installed]"
            
            # Excel files
            elif ext in {'.xlsx', '.xls'}:
                try:
                    import openpyxl
                    wb = openpyxl.load_workbook(filepath, data_only=True)
                    text = ""
                    for sheet in wb.worksheets[:3]:  # First 3 sheets
                        for row in sheet.iter_rows(max_row=100):
                            for cell in row:
                                if cell.value:
                                    text += str(cell.value) + " "
                    return text[:50000]
                except ImportError:
                    return "[XLSX - openpyxl not installed]"
            
            return ""
        except Exception as e:
            return f"[Error reading file: {e}]"
    
    def generate_summary_and_tags(self, text: str, filename: str) -> dict:
        """Use gemma3 to generate summary and tags for file content"""
        if not text or len(text) < 50:
            return {"summary": "File too small or empty", "tags": []}
        
        # Truncate text for AI processing
        text_sample = text[:5000]
        
        prompt = f"""Analyze this file content and provide:
1. A brief summary (1-2 sentences)
2. 10-15 relevant tags/keywords

File name: {filename}
Content:
{text_sample}

Respond in this exact JSON format only:
{{"summary": "your summary here", "tags": ["tag1", "tag2", "tag3", ...]}}
"""
        
        try:
            result = subprocess.run(
                ['ollama', 'run', OLLAMA_MODEL, prompt],
                capture_output=True,
                text=True,
                timeout=60,
                encoding='utf-8',
                errors='ignore'
            )
            
            response = result.stdout.strip()
            
            # Extract JSON from response
            import re
            json_match = re.search(r'\{[^{}]*"summary"[^{}]*"tags"[^{}]*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            
            # Try to parse entire response as JSON
            try:
                return json.loads(response)
            except:
                pass
            
            return {"summary": "Could not parse AI response", "tags": []}
            
        except subprocess.TimeoutExpired:
            return {"summary": "AI timeout", "tags": []}
        except Exception as e:
            return {"summary": f"AI error: {str(e)}", "tags": []}
    
    def should_index_file(self, filepath: str) -> tuple:
        """Check if file should be indexed. Returns (should_index, reason)"""
        try:
            # Check extension
            ext = Path(filepath).suffix.lower()
            if ext not in INDEXABLE_EXTENSIONS:
                return (False, "extension")
            
            # Check size
            size = os.path.getsize(filepath)
            if size > MAX_FILE_SIZE or size == 0:
                return (False, "size")
            
            # Get current file info
            stat = os.stat(filepath)
            current_mtime = datetime.fromtimestamp(stat.st_mtime).isoformat()
            
            # Check if already indexed
            if filepath in self.index["files"]:
                existing = self.index["files"][filepath]
                
                # Check if file was modified (by modification time first, then hash)
                if existing.get("modified") == current_mtime:
                    self.files_skipped += 1
                    return (False, "unchanged")  # Same modification time = unchanged
                
                # Modification time changed - check hash to confirm
                file_hash = self.get_file_hash(filepath)
                if existing.get("hash") == file_hash:
                    # Hash same but mtime different - just update mtime
                    self.index["files"][filepath]["modified"] = current_mtime
                    self.files_skipped += 1
                    return (False, "hash_unchanged")
                
                # File changed - need to re-index
                return (True, "updated")
            
            # New file - needs indexing
            return (True, "new")
        except:
            return (False, "error")
    
    def index_file(self, filepath: str):
        """Index a single file"""
        try:
            self.current_file = filepath
            
            # Get file info
            stat = os.stat(filepath)
            file_hash = self.get_file_hash(filepath)
            
            # Extract text content
            text = self.extract_text(filepath)
            
            # Generate AI summary and tags
            ai_result = self.generate_summary_and_tags(text, os.path.basename(filepath))
            
            # Store in index
            self.index["files"][filepath] = {
                "name": os.path.basename(filepath),
                "path": filepath,
                "type": Path(filepath).suffix.lower(),
                "size": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "indexed_at": datetime.now().isoformat(),
                "hash": file_hash,
                "summary": ai_result.get("summary", ""),
                "tags": ai_result.get("tags", [])
            }
            
            self.files_indexed += 1
            
            # Save periodically (every 10 files)
            if self.files_indexed % 10 == 0:
                self.save_index()
                print(f"📁 Indexed {self.files_indexed} files...")
            
        except Exception as e:
            print(f"❌ Error indexing {filepath}: {e}")
    
    def scan_directory(self, directory: str):
        """Scan a directory for files to index"""
        try:
            for root, dirs, files in os.walk(directory):
                # Skip blacklisted directories
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                
                for filename in files:
                    # Check if we should pause
                    while self.is_paused:
                        time.sleep(1)
                    
                    if not self.is_running:
                        return
                    
                    filepath = os.path.join(root, filename)
                    
                    should_index, reason = self.should_index_file(filepath)
                    if should_index:
                        if reason == "updated":
                            self.files_updated += 1
                        self.index_file(filepath)
                        # Rate limit: 3 files per minute (20 second delay)
                        time.sleep(INDEX_DELAY_SECONDS)
                        
        except PermissionError:
            pass
        except Exception as e:
            print(f"❌ Error scanning {directory}: {e}")
    
    def cleanup_deleted_files(self):
        """Remove entries for files that no longer exist"""
        files_to_remove = []
        for filepath in self.index["files"]:
            if not os.path.exists(filepath):
                files_to_remove.append(filepath)
        
        for filepath in files_to_remove:
            del self.index["files"][filepath]
            self.files_removed += 1
        
        if files_to_remove:
            print(f"🗑️ Removed {len(files_to_remove)} deleted files from index")
    
    def run_indexing(self, continuous=True):
        """Main indexing loop"""
        print("🔍 Starting file indexing...")
        self.is_running = True
        
        while self.is_running:
            # Reset counters for this scan
            self.files_indexed = 0
            self.files_updated = 0
            self.files_skipped = 0
            self.files_removed = 0
            
            # Determine scan mode
            if len(self.index["files"]) == 0:
                self.scan_mode = "initial"
                print("📋 Mode: Initial full scan")
            else:
                self.scan_mode = "incremental"
                print(f"📋 Mode: Incremental update ({len(self.index['files'])} files in index)")
            
            # First, cleanup deleted files
            self.cleanup_deleted_files()
            
            # Index priority directories
            for priority_dir in PRIORITY_DIRS:
                if os.path.exists(priority_dir) and self.is_running:
                    print(f"📂 Scanning: {priority_dir}")
                    self.scan_directory(priority_dir)
            
            # Then scan all drives (only on initial scan and NOT in dev mode)
            if self.is_running and self.scan_mode == "initial" and not DEV_MODE:
                import string
                drives = [f"{d}:\\" for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]
                
                for drive in drives:
                    if not self.is_running:
                        break
                    print(f"💾 Scanning drive: {drive}")
                    self.scan_directory(drive)
            elif DEV_MODE:
                print("📋 DEV_MODE: Skipping full drive scan (Desktop only)")
            
            # Save index
            self.save_index()
            print(f"✅ Scan complete! New: {self.files_indexed}, Updated: {self.files_updated}, Skipped: {self.files_skipped}, Removed: {self.files_removed}")
            
            if not continuous:
                break
            
            # Wait before next scan (5 minutes)
            print("💤 Waiting 5 minutes before next scan...")
            for _ in range(300):  # 5 minutes in seconds
                if not self.is_running:
                    break
                while self.is_paused:
                    time.sleep(1)
                time.sleep(1)
        
        self.is_running = False
    
    def pause(self):
        """Pause indexing (when user is active)"""
        self.is_paused = True
        print("⏸️ Indexing paused")
    
    def resume(self):
        """Resume indexing (when system is idle)"""
        self.is_paused = False
        print("▶️ Indexing resumed")
    
    def stop(self):
        """Stop indexing completely"""
        self.is_running = False
        self.is_paused = False
        self.save_index()
        print("⏹️ Indexing stopped")
    
    def notify_activity(self):
        """Called when user activity is detected"""
        self.last_activity = time.time()
        if self.is_running and not self.is_paused:
            self.pause()
    
    def check_idle(self):
        """Check if system is idle and resume/pause accordingly"""
        idle_time = time.time() - self.last_activity
        if idle_time > MIN_IDLE_TIME:
            if self.is_paused:
                self.resume()
        else:
            if not self.is_paused and self.is_running:
                self.pause()


# Global indexer instance
_indexer = None

def get_indexer() -> FileIndexer:
    """Get or create the global indexer instance"""
    global _indexer
    if _indexer is None:
        _indexer = FileIndexer()
    return _indexer

def start_background_indexing():
    """Start background indexing in a separate thread"""
    indexer = get_indexer()
    
    if indexer.is_running:
        print("⚠️ Indexer already running")
        return
    
    # Start indexing in background thread
    thread = threading.Thread(target=indexer.run_indexing, daemon=True)
    thread.start()
    
    # Start idle checker
    def idle_checker():
        while indexer.is_running:
            indexer.check_idle()
            time.sleep(IDLE_CHECK_INTERVAL)
    
    idle_thread = threading.Thread(target=idle_checker, daemon=True)
    idle_thread.start()
    
    print("🚀 Background indexing started")

def notify_user_activity():
    """Notify the indexer that user is active"""
    indexer = get_indexer()
    indexer.notify_activity()

def get_index_stats() -> dict:
    """Get current indexing statistics"""
    indexer = get_indexer()
    return {
        "is_running": indexer.is_running,
        "is_paused": indexer.is_paused,
        "scan_mode": indexer.scan_mode,
        "files_indexed": indexer.files_indexed,
        "files_updated": indexer.files_updated,
        "files_skipped": indexer.files_skipped,
        "files_removed": indexer.files_removed,
        "current_file": indexer.current_file,
        "total_in_index": len(indexer.index.get("files", {})),
        "last_scan": indexer.index.get("last_scan")
    }

def stop_indexing():
    """Stop the background indexer"""
    indexer = get_indexer()
    indexer.stop()


if __name__ == "__main__":
    # Run standalone for testing
    print("=" * 50)
    print("Murphix File Indexer - Standalone Mode")
    print("=" * 50)
    
    indexer = FileIndexer()
    indexer.run_indexing()
