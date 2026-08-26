"""
Murphix File Indexer v2
=======================
Fast, focused background indexer for user documents.

Design goals:
- Index ONLY documents users actually search for:
  PDF, Word, Excel, PowerPoint, plain text/markdown, CSV, RTF, OpenDocument
- Never descend into system / junk folders (huge skip list + pattern rules)
- Be FAST: heuristic summaries by default (no per-file AI calls);
  AI enrichment is opt-in via MURPHIX_AI_SUMMARIES=1
- One unified, ranked search across filename, path, tags, summary and content

Storage: file_index.json (single source of truth for all Murphix components)
"""

import os
import re
import json
import time
import hashlib
import threading
from datetime import datetime, timedelta
from pathlib import Path

# ============================================================
# Configuration
# ============================================================

INDEX_FILE = "file_index.json"
MAX_FILE_SIZE = 30 * 1024 * 1024          # 30MB hard cap
CONTENT_SAMPLE_CHARS = 1500               # stored per file for deep search
TEXT_READ_CAP = 20000                     # chars read from any document

# Only real user documents - no code, no images, no config noise
DOC_EXTENSIONS = {
    # Documents
    ".pdf", ".docx", ".doc", ".txt", ".md", ".rtf", ".odt",
    # Spreadsheets
    ".xlsx", ".xls", ".csv", ".ods",
    # Presentations
    ".pptx", ".ppt", ".odp",
}

# Friendly filter aliases for search (UI chips / natural queries)
TYPE_ALIASES = {
    "pdf": {".pdf"},
    "word": {".docx", ".doc", ".odt", ".rtf"},
    "document": {".docx", ".doc", ".odt", ".rtf"},
    "excel": {".xlsx", ".xls", ".csv", ".ods"},
    "sheet": {".xlsx", ".xls", ".csv", ".ods"},
    "spreadsheet": {".xlsx", ".xls", ".csv", ".ods"},
    "slide": {".pptx", ".ppt", ".odp"},
    "slides": {".pptx", ".ppt", ".odp"},
    "presentation": {".pptx", ".ppt", ".odp"},
    "text": {".txt", ".md"},
    "note": {".txt", ".md"},
}

# Directories never indexed (exact folder-name match, case-insensitive)
SKIP_DIRS = {
    # Windows internals
    "windows", "program files", "program files (x86)", "programdata",
    "$recycle.bin", "system volume information", "appdata",
    "perflogs", "recovery", "drivers", "dell", "hp",
    # Dev / build noise
    "node_modules", "__pycache__", ".git", ".svn", ".hg",
    "venv", ".venv", "env", ".env", "site-packages", "dist-packages",
    ".gradle", ".m2", ".cargo", ".rustup", ".nuget", ".vscode", ".idea",
    ".qodo", ".next", ".nuxt", "build", "dist", "out", "obj", "bin",
    # Caches & temp
    "cache", "caches", ".cache", "temp", "tmp", ".tmp", "cookies",
    # Browser profiles (gigabytes of noise inside AppData anyway)
    "chrome", "edge", "firefox", "opera", "brave-browser", "chromium",
    # Apps that drown the index
    "steam", "epic games", "origin", "ubisoft", "riot games",
    "discord", "spotify", "docker", "wsl", "packages",
    # Cloud sync internals
    "onedrivetemp", "dropbox.cache",
}

# Folder-name substrings that mark a directory as off-limits
SKIP_DIR_PATTERNS = (
    "cache", "cookie", "temp", "trash", "backup",
)

# Where real documents live - scanned first, always
def _home():
    return os.path.expanduser("~")

PRIORITY_DIRS = [
    p for p in [
        os.path.join(_home(), "Desktop"),
        os.path.join(_home(), "Documents"),
        os.path.join(_home(), "Downloads"),
        os.path.join(_home(), "OneDrive", "Desktop"),
        os.path.join(_home(), "OneDrive", "Documents"),
        os.path.join(_home(), "OneDrive", "Documents"),
    ] if os.path.isdir(p)
]

# Extra roots worth scanning once (music/pictures excluded on purpose)
SECONDARY_DIRS = [
    p for p in [
        _home(),
    ] if os.path.isdir(p)
]

# Scan entire drives only when explicitly asked
SCAN_ALL_DRIVES = os.environ.get("MURPHIX_SCAN_ALL", "0") == "1"

# AI summaries are opt-in - heuristic summaries make indexing ~1000x faster
ENABLE_AI_SUMMARIES = os.environ.get("MURPHIX_AI_SUMMARIES", "0") == "1"
OLLAMA_MODEL = "gemma3:latest"

INTER_FILE_DELAY = 0.02                   # gentle pace, no more 20s sleeps
SCAN_INTERVAL_SECONDS = 300               # rescan every 5 minutes
IDLE_CHECK_INTERVAL = 30
MIN_IDLE_TIME = 45

# Common english stopwords for tag extraction
_STOPWORDS = {
    "the", "and", "for", "with", "this", "that", "from", "into", "your",
    "have", "will", "would", "there", "their", "about", "which", "when",
    "what", "were", "been", "also", "than", "then", "them", "they",
    "http", "https", "www", "com", "www.", "page", "date", "name",
}


def _dir_should_skip(dir_name: str) -> bool:
    """Decide whether a directory should be descended into."""
    d = dir_name.lower()
    if d.startswith(".") or d.startswith("$"):
        return True
    if d in SKIP_DIRS:
        return True
    if any(pat in d for pat in SKIP_DIR_PATTERNS):
        return True
    return False


# ============================================================
# Indexer
# ============================================================

class FileIndexer:
    def __init__(self):
        self.index = self._load_and_migrate()
        self.is_running = False
        self.is_paused = False
        self.last_activity = time.time()
        self.files_indexed = 0
        self.files_updated = 0
        self.files_skipped = 0
        self.files_removed = 0
        self.current_file = None
        self.scan_mode = "initial"
        self._lock = threading.RLock()

    # ---------------- storage ----------------

    def _load_and_migrate(self) -> dict:
        """Load index; prune entries that no longer match DOC policy."""
        data = {"files": {}, "last_scan": None, "stats": {}}
        if os.path.exists(INDEX_FILE):
            try:
                with open(INDEX_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                data.setdefault("files", {})
            except Exception:
                data = {"files": {}, "last_scan": None, "stats": {}}

        # Migration: drop anything that is not a user document
        pruned = {
            p: e for p, e in data["files"].items()
            if Path(p).suffix.lower() in DOC_EXTENSIONS
        }
        dropped = len(data["files"]) - len(pruned)
        if dropped:
            print(f"🧹 Pruned {dropped} non-document entries from index")
        data["files"] = pruned
        return data

    def save_index(self):
        with self._lock:
            self.index["last_scan"] = datetime.now().isoformat()
            self.index["stats"] = {
                "total_files": len(self.index["files"]),
                "new_indexed": self.files_indexed,
                "updated": self.files_updated,
                "skipped": self.files_skipped,
                "removed": self.files_removed,
                "mode": self.scan_mode,
            }
            tmp = INDEX_FILE + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self.index, f, indent=1, ensure_ascii=False)
                os.replace(tmp, INDEX_FILE)
            except Exception as e:
                print(f"⚠️ Index save failed: {e}")

    # ---------------- helpers ----------------

    @staticmethod
    def get_file_hash(filepath: str):
        try:
            h = hashlib.md5()
            with open(filepath, "rb") as f:
                h.update(f.read(65536))
            return h.hexdigest()
        except Exception:
            return None

    @staticmethod
    def extract_text(filepath: str) -> str:
        """Extract searchable text from a document."""
        ext = Path(filepath).suffix.lower()
        try:
            if ext in {".txt", ".md", ".csv", ".rtf"}:
                with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read(TEXT_READ_CAP)

            if ext == ".pdf":
                try:
                    import fitz  # PyMuPDF - already a project dependency, much faster than PyPDF2
                    with fitz.open(filepath) as doc:
                        text = ""
                        for page in doc:
                            text += page.get_text()
                            if len(text) > TEXT_READ_CAP:
                                break
                        return text[:TEXT_READ_CAP]
                except Exception:
                    return ""

            if ext == ".docx":
                try:
                    from docx import Document
                    doc = Document(filepath)
                    parts = [p.text for p in doc.paragraphs if p.text]
                    text = "\n".join(parts)
                    # tables often hold the real data
                    for table in doc.tables[:10]:
                        for row in table.rows:
                            text += "\n" + "\t".join(c.text for c in row.cells)
                    return text[:TEXT_READ_CAP]
                except Exception:
                    return ""

            if ext == ".xlsx":
                try:
                    import openpyxl
                    wb = openpyxl.load_workbook(filepath, data_only=True, read_only=True)
                    text = ""
                    for sheet in wb.worksheets[:5]:
                        for row in sheet.iter_rows(max_row=200):
                            vals = [str(c.value) for c in row if c.value is not None]
                            if vals:
                                text += " | ".join(vals) + "\n"
                            if len(text) > TEXT_READ_CAP:
                                break
                    wb.close()
                    return text[:TEXT_READ_CAP]
                except Exception:
                    return ""

            if ext == ".pptx":
                try:
                    from pptx import Presentation
                    prs = Presentation(filepath)
                    text = ""
                    for slide in prs.slides:
                        for shape in slide.shapes:
                            if shape.has_text_frame:
                                text += shape.text_frame.text + "\n"
                    return text[:TEXT_READ_CAP]
                except Exception:
                    return ""
        except Exception:
            return ""
        # .doc / .xls legacy formats need extra parsers - metadata-only indexing
        return ""

    @staticmethod
    def _heuristic_summary(text: str, filepath: str) -> str:
        """Fast, dependency-free summary: first meaningful lines of the doc."""
        if not text:
            return ""
        lines = []
        for raw in text.splitlines():
            line = re.sub(r"\s+", " ", raw).strip()
            if len(line) >= 8 and not line.startswith(("http", "www.")):
                lines.append(line)
            if sum(len(l) for l in lines) > 220 or len(lines) >= 3:
                break
        summary = " … ".join(lines)[:260]
        return summary

    @staticmethod
    def _extract_tags(text: str, filename: str) -> list:
        words = re.findall(r"[a-zA-Z][a-zA-Z0-9_']{3,}", (text or "")[:4000].lower())
        counts = {}
        for w in words:
            if w not in _STOPWORDS:
                counts[w] = counts.get(w, 0) + 1
        top = [w for w, _ in sorted(counts.items(), key=lambda kv: -kv[1])[:6]]
        name_words = [w.lower() for w in re.findall(r"[A-Za-z0-9]+", Path(filename).stem) if len(w) > 2]
        tags = []
        for t in name_words + top:
            if t not in tags:
                tags.append(t)
        return tags[:8]

    def generate_summary_and_tags(self, text: str, filename: str) -> dict:
        """AI summaries only when explicitly enabled; heuristics otherwise."""
        summary = self._heuristic_summary(text, filename)
        tags = self._extract_tags(text, filename)
        if ENABLE_AI_SUMMARIES and len(text or "") > 200:
            try:
                import subprocess
                prompt = (
                    'Summarize this document in one sentence and give 8 keywords. '
                    'Reply as JSON: {"summary": "...", "tags": ["...", ...]}\n\n'
                    f"File: {filename}\n{text[:4000]}"
                )
                result = subprocess.run(
                    ["ollama", "run", OLLAMA_MODEL, prompt],
                    capture_output=True, text=True, timeout=60,
                    encoding="utf-8", errors="ignore",
                )
                m = re.search(r"\{[^{}]*\"summary\"[^{}]*\}", result.stdout, re.DOTALL)
                if m:
                    parsed = json.loads(m.group())
                    if parsed.get("summary"):
                        summary = parsed["summary"]
                    if isinstance(parsed.get("tags"), list) and parsed["tags"]:
                        tags = [str(t) for t in parsed["tags"]][:8]
            except Exception:
                pass  # heuristics already provide a usable fallback
        return {"summary": summary, "tags": tags}

    # ---------------- decision ----------------

    def should_index_file(self, filepath: str):
        ext = Path(filepath).suffix.lower()
        if ext not in DOC_EXTENSIONS:
            return (False, "extension")
        try:
            stat = os.stat(filepath)
        except OSError:
            return (False, "error")
        if stat.st_size == 0 or stat.st_size > MAX_FILE_SIZE:
            return (False, "size")

        current_mtime = datetime.fromtimestamp(stat.st_mtime).isoformat()
        with self._lock:
            existing = self.index["files"].get(filepath)
        if existing:
            if existing.get("modified") == current_mtime:
                self.files_skipped += 1
                return (False, "unchanged")
            if existing.get("hash") == self.get_file_hash(filepath):
                with self._lock:
                    self.index["files"][filepath]["modified"] = current_mtime
                self.files_skipped += 1
                return (False, "hash_unchanged")
            return (True, "updated")
        return (True, "new")

    def index_file(self, filepath: str, reason: str):
        try:
            stat = os.stat(filepath)
            text = self.extract_text(filepath)
            ai = self.generate_summary_and_tags(text, os.path.basename(filepath))
            entry = {
                "name": os.path.basename(filepath),
                "path": filepath,
                "type": Path(filepath).suffix.lower(),
                "size": stat.st_size,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "indexed_at": datetime.now().isoformat(),
                "hash": self.get_file_hash(filepath),
                "summary": ai.get("summary", ""),
                "tags": ai.get("tags", []),
                "content": (text or "")[:CONTENT_SAMPLE_CHARS].lower(),
            }
            with self._lock:
                self.index["files"][filepath] = entry
            if reason == "updated":
                self.files_updated += 1
            else:
                self.files_indexed += 1
        except Exception as e:
            print(f"❌ Error indexing {filepath}: {e}")

    # ---------------- scanning ----------------

    def scan_directory(self, directory: str):
        try:
            for root, dirs, files in os.walk(directory):
                dirs[:] = [d for d in dirs if not _dir_should_skip(d)]
                for filename in files:
                    while self.is_paused:
                        time.sleep(0.5)
                    if not self.is_running:
                        return
                    filepath = os.path.join(root, filename)
                    should, reason = self.should_index_file(filepath)
                    if should:
                        self.current_file = filepath
                        self.index_file(filepath, reason)
                        time.sleep(INTER_FILE_DELAY)
        except PermissionError:
            pass
        except Exception as e:
            print(f"❌ Error scanning {directory}: {e}")

    def cleanup_deleted_files(self):
        stale = [p for p in list(self.index["files"].keys()) if not os.path.exists(p)]
        for p in stale:
            with self._lock:
                del self.index["files"][p]
            self.files_removed += 1
        if stale:
            print(f"🗑️ Removed {len(stale)} deleted files from index")

    def run_indexing(self, continuous=True):
        print("🔍 Starting file indexing...")
        self.is_running = True

        while self.is_running:
            self.files_indexed = 0
            self.files_updated = 0
            self.files_skipped = 0
            self.files_removed = 0
            self.scan_mode = "initial" if len(self.index["files"]) == 0 else "incremental"
            print(f"📋 Mode: {self.scan_mode} ({len(self.index['files'])} docs indexed)")

            self.cleanup_deleted_files()

            for d in PRIORITY_DIRS:
                if not self.is_running:
                    break
                print(f"📂 Scanning: {d}")
                self.scan_directory(d)

            if self.is_running:
                print(f"📂 Scanning home: {_home()}")
                self.scan_directory(_home())

            if self.is_running and SCAN_ALL_DRIVES:
                import string
                for letter in string.ascii_uppercase:
                    drive = f"{letter}:\\"
                    if os.path.exists(drive) and self.is_running:
                        print(f"💾 Scanning drive: {drive}")
                        self.scan_directory(drive)

            self.save_index()
            print(
                f"✅ Scan complete! New: {self.files_indexed}, Updated: {self.files_updated}, "
                f"Skipped: {self.files_skipped}, Removed: {self.files_removed}, "
                f"Total docs: {len(self.index['files'])}"
            )

            if not continuous:
                break

            print(f"💤 Waiting before next scan ({SCAN_INTERVAL_SECONDS // 60} min)...")
            waited = 0
            while waited < SCAN_INTERVAL_SECONDS and self.is_running:
                if not self.is_paused:
                    time.sleep(1)
                    waited += 1
                else:
                    time.sleep(1)

        self.is_running = False

    # ---------------- lifecycle ----------------

    def pause(self):
        self.is_paused = True

    def resume(self):
        self.is_paused = False

    def stop(self):
        self.is_running = False
        self.is_paused = False
        self.save_index()

    def notify_activity(self):
        self.last_activity = time.time()
        if self.is_running and not self.is_paused:
            self.pause()

    def check_idle(self):
        idle = time.time() - self.last_activity
        if idle > MIN_IDLE_TIME:
            self.resume()
        elif self.is_running:
            self.pause()


# ============================================================
# Unified ranked search
# ============================================================

def _resolve_type_filter(type_filter):
    if not type_filter:
        return None
    t = type_filter.lower().lstrip(".")
    if t in TYPE_ALIASES:
        return TYPE_ALIASES[t]
    if not t.startswith("."):
        t = "." + t
    return {t}


def _snippet_for(entry, terms):
    """Small context window around the first matching term."""
    hay = (entry.get("content") or "") or (entry.get("summary") or "").lower()
    for term in terms:
        idx = hay.find(term)
        if idx != -1:
            start = max(0, idx - 40)
            end = min(len(hay), idx + 90)
            return ("…" if start else "") + hay[start:end].strip() + ("…" if end < len(hay) else "")
    return (entry.get("summary") or "")[:130]


def search_index(query: str, type_filter: str = None, limit: int = 50) -> dict:
    """
    Ranked multi-term search over the live index.
    Score weights: exact name > name prefix > name contains > tags >
    path > summary > content. Recent files get a small boost.
    """
    indexer = get_indexer()
    exts = _resolve_type_filter(type_filter)
    query = (query or "").strip()
    terms = [t for t in re.findall(r"\w+", query.lower()) if len(t) >= 2]

    now = datetime.now()
    results = []

    with indexer._lock:
        entries = list(indexer.index["files"].values())

    for entry in entries:
        if exts and entry.get("type") not in exts:
            continue

        name = entry.get("name", "").lower()
        stem = Path(name).stem.lower()
        path = entry.get("path", "").lower()
        tags = " ".join(entry.get("tags", [])).lower()
        summary = (entry.get("summary") or "").lower()
        content = entry.get("content") or ""

        score = 0
        matched_all = True

        for term in terms:
            s = 0
            if stem == term:
                s += 120
            elif stem.startswith(term):
                s += 70
            elif term in name:
                s += 45
            matched_term = s > 0
            if term in tags:
                s += 28
                matched_term = True
            if term in path:
                s += 12
                matched_term = True
            if term in summary:
                s += 18
                matched_term = True
            if term in content:
                s += 8
                matched_term = True
            if not matched_term:
                matched_all = False
                break
            score += s

        if not matched_all:
            continue

        # recency boost
        try:
            mod_days = (now - datetime.fromisoformat(entry.get("modified"))).days
            if mod_days <= 7:
                score += 8
            elif mod_days <= 30:
                score += 4
        except Exception:
            pass

        out = {k: entry.get(k) for k in ("name", "path", "type", "size", "modified", "summary", "tags")}
        out["score"] = score
        out["snippet"] = _snippet_for(entry, terms) if terms else (entry.get("summary") or "")[:130]
        results.append(out)

    results.sort(key=lambda r: (-r["score"], r.get("modified") or ""), reverse=False)
    results.sort(key=lambda r: -r["score"])
    return {
        "results": results[:limit],
        "total": len(results),
        "indexed_docs": len(entries),
    }


# ============================================================
# Global instance & lifecycle API (unchanged signatures)
# ============================================================

_indexer = None


def get_indexer() -> FileIndexer:
    global _indexer
    if _indexer is None:
        _indexer = FileIndexer()
    return _indexer


def start_background_indexing():
    indexer = get_indexer()
    if indexer.is_running:
        print("⚠️ Indexer already running")
        return
    threading.Thread(target=indexer.run_indexing, daemon=True).start()

    def idle_checker():
        while indexer.is_running:
            indexer.check_idle()
            time.sleep(IDLE_CHECK_INTERVAL)

    threading.Thread(target=idle_checker, daemon=True).start()
    print("🚀 Background indexing started")


def notify_user_activity():
    get_indexer().notify_activity()


def get_index_stats() -> dict:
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
        "last_scan": indexer.index.get("last_scan"),
    }


def stop_indexing():
    get_indexer().stop()


if __name__ == "__main__":
    print("=" * 50)
    print("Murphix File Indexer v2 - Standalone Mode")
    print("=" * 50)
    FileIndexer().run_indexing(continuous=False)
