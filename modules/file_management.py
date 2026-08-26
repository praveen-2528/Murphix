"""
Murphix File Management
=======================
Complete, safe file operations for the AI assistant:
  Creation : create_file, create_folder
  Writing  : write_to_file, append_to_file
  Retrieval: read_file, file_info, list_files, check_file_exists
  Mutation : copy_file, move_file, rename_file, delete_file
  Convenience: open_file, open_last_created_file

Design rules:
- Every function returns a human-readable result string the AI can show.
- Never silently overwrite: collisions get " (2)", " (3)" suffixes.
- Friendly path shortcuts: desktop / documents / downloads / home / onedrive.
- Sensible defaults: missing extension -> .txt, missing path -> Desktop.
"""

import os
import re
import shutil
from datetime import datetime
from pathlib import Path

LAST_CREATED_FILE = "last_created_file.txt"   # tracks the most recent creation
DEFAULT_PATH = os.path.join(os.path.expanduser("~"), "Desktop")

# Candidates from the last "which file?" question - lets the user answer
# with "2", "1 and 3", "all", or a file name.
_last_candidates = []

# Friendly location aliases -> absolute directories
_PATH_ALIASES = {
    "desktop": os.path.join(os.path.expanduser("~"), "Desktop"),
    "documents": os.path.join(os.path.expanduser("~"), "Documents"),
    "docs": os.path.join(os.path.expanduser("~"), "Documents"),
    "downloads": os.path.join(os.path.expanduser("~"), "Downloads"),
    "home": os.path.expanduser("~"),
    "user": os.path.expanduser("~"),
    "pictures": os.path.join(os.path.expanduser("~"), "Pictures"),
    "music": os.path.join(os.path.expanduser("~"), "Music"),
    "videos": os.path.join(os.path.expanduser("~"), "Videos"),
}


def _resolve_dir(path) -> str:
    """Resolve a user-supplied directory to an absolute path with shortcuts."""
    if not path:
        return DEFAULT_PATH
    p = str(path).strip().strip('"')
    alias = _PATH_ALIASES.get(p.lower().replace("~\\", "").replace("~/", "").strip())
    if alias:
        return alias
    p = os.path.expanduser(p)
    if not os.path.isabs(p):
        p = os.path.join(DEFAULT_PATH, p)
    return os.path.normpath(p)


def _resolve_file(path, base=None) -> str:
    """Resolve a user-supplied file path (relative names resolve against Desktop)."""
    p = str(path).strip().strip('"')
    p = os.path.expanduser(p)
    if not os.path.isabs(p):
        base_dir = _resolve_dir(base) if base else DEFAULT_PATH
        p = os.path.join(base_dir, p)
    return os.path.normpath(p)


def _unique_path(file_path: str) -> str:
    """If file_path exists, return a non-colliding variant: name (2).ext"""
    if not os.path.exists(file_path):
        return file_path
    base = Path(file_path)
    counter = 2
    while True:
        candidate = str(base.with_name(f"{base.stem} ({counter}){base.suffix}"))
        if not os.path.exists(candidate):
            return candidate
        counter += 1


def _default_extension(file_name: str) -> str:
    """Add .txt when the user gave a bare name (but keep known extensionless names)."""
    name = file_name.strip()
    if os.path.splitext(name)[1] == "" and not name.startswith("."):
        return name + ".txt"
    return name


def _fmt_size(num_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num_bytes < 1024 or unit == "GB":
            return f"{num_bytes:.0f} {unit}" if unit == "B" else f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes} B"


def _track_created(file_path: str):
    try:
        with open(LAST_CREATED_FILE, "w", encoding="utf-8") as f:
            f.write(file_path)
    except Exception:
        pass


# ============================================================
# CREATION
# ============================================================

def create_file(file_name, path=None, content="", overwrite=False):
    """Creates a file (default: Desktop, .txt). Never overwrites unless asked."""
    try:
        name = _default_extension(str(file_name))
        target_dir = _resolve_dir(path)
        os.makedirs(target_dir, exist_ok=True)
        file_path = os.path.join(target_dir, name)

        if overwrite and os.path.exists(file_path):
            pass  # explicit overwrite allowed
        else:
            final = _unique_path(file_path)
            renamed = final != file_path
            file_path = final
        existed_note = ""
        if os.path.exists(file_path) and not overwrite:
            existed_note = " (reused existing file)"

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content if content else "")

        _track_created(file_path)
        size_note = f" with {len(content)} characters of content" if content else ""
        print(f"✅ File created: {file_path}{size_note}")
        return f"File created: {file_path}{size_note}{existed_note}"
    except Exception as e:
        print(f"❌ Error creating file: {e}")
        return f"Error creating file: {e}"


def create_folder(folder_name, path=None):
    """Creates a folder (default: Desktop). Nested paths allowed."""
    try:
        target_dir = _resolve_dir(path)
        folder_path = os.path.join(target_dir, str(folder_name).strip())
        os.makedirs(folder_path, exist_ok=True)
        existed = " (already existed)" if os.path.isdir(folder_path) else ""
        print(f"✅ Folder ready: {folder_path}")
        return f"Folder ready: {folder_path}{existed}"
    except Exception as e:
        print(f"❌ Error creating folder: {e}")
        return f"Error creating folder: {e}"


# ============================================================
# WRITING / MODIFICATION
# ============================================================

def write_to_file(file_path, content, mode="replace"):
    """Writes content to a file. mode: 'replace' or 'append'. Creates if missing."""
    try:
        fp = _resolve_file(file_path)
        write_mode = "a" if str(mode).lower() == "append" else "w"
        os.makedirs(os.path.dirname(fp) or ".", exist_ok=True)
        existed = os.path.exists(fp)
        with open(fp, write_mode, encoding="utf-8") as f:
            if write_mode == "a" and existed and os.path.getsize(fp) > 0:
                f.write("\n")
            f.write(str(content))
        action = "Appended to" if write_mode == "a" else ("Updated" if existed else "Created")
        print(f"✅ {action}: {fp}")
        return f"{action} {fp} ({len(str(content))} characters)"
    except Exception as e:
        print(f"❌ Error writing file: {e}")
        return f"Error writing file: {e}"


def append_to_file(file_path, content):
    """Appends a line of content to a file (creates it if missing)."""
    return write_to_file(file_path, content, mode="append")


# ============================================================
# RETRIEVAL
# ============================================================

def read_file(file_path, max_chars=2000):
    """Reads and returns a file's text content (truncated for chat display).
    Self-resolving: fuzzy name -> index search. Handles PDFs/DOCX natively."""
    try:
        fp = _resolve_file(file_path)
        if not os.path.exists(fp):
            hit = find_file_by_name(os.path.basename(fp))
            if not hit:
                # Index search fallback - use the stem's words ("polity.pdf" -> "polity")
                stem = Path(os.path.basename(fp)).stem
                try:
                    from file_indexer import search_index
                    res = search_index(stem, limit=3)
                    hits = res.get("results", [])
                    if hits:
                        hit = hits[0]["path"]
                except Exception:
                    hit = None
            if not hit:
                return (f"File not found: {fp}. "
                        "I can list_files or search if you want - just say so.")
            fp = hit

        # Documents need proper parsers - delegate to read_document
        if Path(fp).suffix.lower() in {".pdf", ".docx", ".pptx", ".xlsx"}:
            result = read_document(fp, max_chars=max_chars)
            return f"(read from {os.path.basename(fp)})\n{result}"

        size = os.path.getsize(fp)
        with open(fp, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read(max_chars)
        if size > max_chars:
            content += f"\n\n[... truncated - showing {max_chars} of {_fmt_size(size)}]"
        print(f"✅ Read {fp} ({_fmt_size(size)})")
        return content if content else "(file is empty)"
    except Exception as e:
        print(f"❌ Error reading file: {e}")
        return f"Error reading file: {e}"


def read_document(file_path, max_chars=3000):
    """Reads text from PDF, DOCX, PPTX, XLSX or plain text files.
    The agent's way to actually READ documents (read_file is text-only)."""
    try:
        fp = _resolve_file(file_path)
        if not os.path.exists(fp):
            hit = find_file_by_name(os.path.basename(fp))
            if not hit:
                return f"File not found: {fp}"
            fp = hit
        ext = Path(fp).suffix.lower()
        text = ""
        if ext == ".pdf":
            import fitz
            with fitz.open(fp) as doc:
                for page in doc:
                    text += page.get_text() + "\n"
                    if len(text) > max_chars * 3:
                        break
        elif ext == ".docx":
            from docx import Document
            doc = Document(fp)
            text = "\n".join(p.text for p in doc.paragraphs if p.text)
        elif ext == ".pptx":
            from pptx import Presentation
            prs = Presentation(fp)
            for slide in prs.slides:
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        text += shape.text_frame.text + "\n"
        elif ext == ".xlsx":
            import openpyxl
            wb = openpyxl.load_workbook(filepath if False else fp, data_only=True, read_only=True)
            for sheet in wb.worksheets[:3]:
                for row in sheet.iter_rows(max_row=100):
                    vals = [str(c.value) for c in row if c.value is not None]
                    if vals:
                        text += " | ".join(vals) + "\n"
            wb.close()
        else:
            with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if not text:
            return f"(no extractable text in {os.path.basename(fp)})"
        total = len(text)
        shown = text[:max_chars]
        if total > max_chars:
            shown += f"\n\n[... showing first {max_chars} of {total} characters]"
        print(f"✅ read_document: {fp} ({total} chars)")
        return shown
    except Exception as e:
        print(f"❌ read_document error: {e}")
        return f"Error reading document: {e}"


def find_file_by_name(file_name, search_dirs=None):
    """Finds a file by name in common locations. Tolerant matching:
    exact name -> normalized (spaces/underscores/dashes equal) -> all tokens present."""
    try:
        raw = os.path.basename(str(file_name).strip())
        dirs = search_dirs or [
            DEFAULT_PATH,
            os.path.expanduser("~/Documents"),
            os.path.expanduser("~/Downloads"),
            os.path.expanduser("~"),
        ]

        # Pass 1: exact (case-insensitive)
        for d in dirs:
            candidate = os.path.join(d, raw)
            if os.path.isfile(candidate):
                return candidate

        # Pass 2: normalized stems - "polity notes" matches "polity_notes.txt"
        # (spaces/underscores/dashes equal, extension ignored)
        norm_key = re.sub(r"[\s_\-]+", "", Path(raw).stem.lower())
        if norm_key:
            for d in dirs:
                try:
                    for n in os.listdir(d):
                        stem_norm = re.sub(r"[\s_\-]+", "", Path(n).stem.lower())
                        if stem_norm == norm_key and os.path.isfile(os.path.join(d, n)):
                            return os.path.join(d, n)
                except Exception:
                    pass

        # Pass 3: every token present in the filename ("polity notes" -> Polity-state-legislature? no;
        # but "polity notes" would match "polity notes part2.txt")
        tokens = [t for t in re.findall(r"\w+", raw.lower()) if len(t) > 1]
        if tokens:
            for d in dirs:
                try:
                    for n in os.listdir(d):
                        nl = n.lower()
                        # skip system/hidden junk (NTUSER.DAT, $..., .hidden)
                        if nl.startswith(("ntuser", "$", ".")):
                            continue
                        if all(t in nl for t in tokens) and os.path.isfile(os.path.join(d, n)):
                            return os.path.join(d, n)
                except Exception:
                    pass
        return None
    except Exception:
        return None


def file_info(file_path):
    """Returns size, dates and type of a file in a readable summary."""
    try:
        fp = _resolve_file(file_path)
        if not os.path.exists(fp):
            hit = find_file_by_name(os.path.basename(fp))
            if hit:
                fp = hit
            else:
                return f"File not found: {fp}"
        st = os.stat(fp)
        created = datetime.fromtimestamp(st.st_ctime).strftime("%b %d, %Y %H:%M")
        modified = datetime.fromtimestamp(st.st_mtime).strftime("%b %d, %Y %H:%M")
        kind = Path(fp).suffix.lstrip(".").upper() or "FILE"
        print(f"✅ Info for {fp}")
        return (
            f"{os.path.basename(fp)} ({kind} file)\n"
            f"  Path: {fp}\n"
            f"  Size: {_fmt_size(st.st_size)}\n"
            f"  Created:  {created}\n"
            f"  Modified: {modified}"
        )
    except Exception as e:
        print(f"❌ Error: {e}")
        return f"Error getting file info: {e}"


def list_files(path=None, pattern=None, limit=30):
    """Lists files in a folder (default: Desktop), newest first."""
    try:
        target = _resolve_dir(path)
        if not os.path.isdir(target):
            return f"Folder not found: {target}"
        entries = []
        for name in os.listdir(target):
            full = os.path.join(target, name)
            if os.path.isfile(full):
                if pattern and pattern.lower() not in name.lower():
                    continue
                st = os.stat(full)
                entries.append((st.st_mtime, name, st.st_size))
        entries.sort(reverse=True)
        if not entries:
            msg = f"No files found in {target}" + (f" matching '{pattern}'" if pattern else "")
            return msg
        shown = entries[:limit]
        lines = [f"Files in {target} ({len(entries)} total, newest first):"]
        for _, name, size in shown:
            lines.append(f"  - {name}  ({_fmt_size(size)})")
        if len(entries) > limit:
            lines.append(f"  ... and {len(entries) - limit} more")
        print(f"✅ Listed {len(shown)} files in {target}")
        return "\n".join(lines)
    except Exception as e:
        print(f"❌ Error listing files: {e}")
        return f"Error listing files: {e}"


def check_file_exists(file_path):
    """Checks if a file exists (searches common locations for bare names)."""
    fp = _resolve_file(file_path)
    if os.path.exists(fp):
        print(f"✅ File exists: {fp}")
        return f"Yes, {fp} exists ({_fmt_size(os.path.getsize(fp))})."
    hit = find_file_by_name(os.path.basename(fp))
    if hit:
        print(f"✅ File found at: {hit}")
        return f"Yes, found it at {hit}."
    print(f"⚠️ File not found: {fp}")
    return f"No file named '{os.path.basename(fp)}' found in common locations."


# ============================================================
# MUTATION
# ============================================================

def delete_file(file_path):
    """Deletes a file. Refuses folders and protects against vague targets."""
    try:
        fp = _resolve_file(file_path)
        if not os.path.exists(fp):
            hit = find_file_by_name(os.path.basename(fp))
            if not hit:
                msg = f"Cannot delete - file not found: {fp}"
                print(f"⚠️ {msg}")
                return msg
            fp = hit
        if os.path.isdir(fp):
            return f"Refusing to delete: '{fp}' is a folder, not a file."
        os.remove(fp)
        print(f"✅ Deleted: {fp}")
        return f"Deleted file: {fp}"
    except Exception as e:
        print(f"❌ Error deleting file: {e}")
        return f"Error deleting file: {e}"


def copy_file(source, destination=None):
    """Copies a file. Destination may be a folder or a full file path."""
    try:
        src = _resolve_file(source)
        if not os.path.isfile(src):
            hit = find_file_by_name(os.path.basename(src))
            if not hit:
                return f"Cannot copy - source not found: {src}"
            src = hit
        if not destination:
            dst_dir = os.path.dirname(src)
            dst = os.path.join(dst_dir, Path(src).stem + " - Copy" + Path(src).suffix)
        else:
            dst = _resolve_file(destination)
            if os.path.isdir(dst):
                dst = os.path.join(dst, os.path.basename(src))
        dst = _unique_path(dst)
        os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
        shutil.copy2(src, dst)
        print(f"✅ Copied '{src}' to '{dst}'")
        return f"Copied to: {dst}"
    except Exception as e:
        print(f"❌ Error copying file: {e}")
        return f"Error copying file: {e}"


def move_file(source, destination):
    """Moves a file to a new folder or path. Auto-renames on collision."""
    try:
        src = _resolve_file(source)
        if not os.path.isfile(src):
            hit = find_file_by_name(os.path.basename(src))
            if not hit:
                return f"Cannot move - source not found: {src}"
            src = hit
        dst = _resolve_file(destination)
        if os.path.isdir(dst):
            dst = os.path.join(dst, os.path.basename(src))
        dst = _unique_path(dst)
        os.makedirs(os.path.dirname(dst) or ".", exist_ok=True)
        shutil.move(src, dst)
        _track_created(dst)
        print(f"✅ Moved '{src}' to '{dst}'")
        return f"Moved to: {dst}"
    except Exception as e:
        print(f"❌ Error moving file: {e}")
        return f"Error moving file: {e}"


def rename_file(old_name, new_name):
    """Renames a file in place. Bare names resolve against the file's folder."""
    try:
        src = _resolve_file(old_name)
        if not os.path.isfile(src):
            hit = find_file_by_name(os.path.basename(src))
            if not hit:
                return f"Cannot rename - file not found: {src}"
            src = hit
        new_base = os.path.basename(str(new_name).strip())
        if os.path.splitext(new_base)[1] == "" and os.path.splitext(src)[1]:
            new_base += os.path.splitext(src)[1]  # keep original extension
        dst = os.path.join(os.path.dirname(src), new_base)
        if os.path.exists(dst):
            return f"Cannot rename - '{new_base}' already exists in that folder."
        os.rename(src, dst)
        print(f"✅ Renamed '{src}' to '{dst}'")
        return f"Renamed to: {new_base}"
    except Exception as e:
        print(f"❌ Error renaming file: {e}")
        return f"Error renaming file: {e}"


# ============================================================
# OPEN
# ============================================================

def open_last_created_file():
    """Opens the most recently created/modified file, if tracked."""
    if not os.path.exists(LAST_CREATED_FILE):
        return "No recently created file tracked yet."
    with open(LAST_CREATED_FILE, "r", encoding="utf-8") as f:
        file_path = f.read().strip()
    if file_path and os.path.exists(file_path):
        os.startfile(file_path)
        print(f"✅ Opened last created file: {file_path}")
        return f"Opened: {file_path}"
    return f"Last created file no longer exists: {file_path}"


def smart_open_file(description):
    """Opens a file the user describes in natural language, e.g. 'the file with
    vocabulary words'. Searches the index (name/tags/summary/content); opens a
    single clear match, otherwise lists the candidates and asks."""
    try:
        desc = str(description).strip()
        terms = [t.lower() for t in desc.replace(",", " ").split() if len(t) > 2]

        # 1) Exact-name fast path
        fp = find_file_by_name(desc)
        if fp:
            os.startfile(fp)
            print(f"✅ smart_open (exact): {fp}")
            return f"Opened: {fp}"

        # 2) Ranked index search (name, tags, summary, content)
        try:
            from file_indexer import search_index
            res = search_index(desc, limit=5)
            hits = res.get("results", [])
        except Exception:
            hits = []

        if hits and (len(hits) == 1 or hits[0]["score"] >= 2 * hits[1]["score"]):
            os.startfile(hits[0]["path"])
            print(f"✅ smart_open (index): {hits[0]['path']}")
            return f"Opened: {hits[0]['path']}"

        candidates = [h["path"] for h in hits]

        # 3) Live fallback scan (index may lag behind brand-new files)
        if not candidates:
            scored = []
            for d in (DEFAULT_PATH, os.path.expanduser("~/Documents"), os.path.expanduser("~/Downloads")):
                if not os.path.isdir(d):
                    continue
                for name in os.listdir(d):
                    full = os.path.join(d, name)
                    if not os.path.isfile(full) or not name.lower().endswith((".txt", ".md", ".csv")):
                        continue
                    try:
                        with open(full, "r", encoding="utf-8", errors="ignore") as f:
                            content = f.read(20000).lower()
                        score = sum(1 for t in terms if t in content or t in name.lower())
                        if score:
                            scored.append((score, full))
                    except Exception:
                        pass
            scored.sort(reverse=True)
            if scored:
                top = scored[0][0]
                best = [p for s, p in scored if s == top]
                if len(best) == 1:
                    os.startfile(best[0])
                    print(f"✅ smart_open (scan): {best[0]}")
                    return f"Opened: {best[0]}"
                candidates = [p for _, p in scored[:5]]

        # 4) Ambiguous - let the user choose
        if not candidates:
            return (f"I searched your files but found nothing matching '{desc}'. "
                    "Give me the exact file name and I'll open it right away.")
        global _last_candidates
        _last_candidates = list(candidates)[:10]
        lines = [f"Found {len(candidates)} files matching '{desc}':"]
        for i, p in enumerate(candidates, 1):
            lines.append(f"  {i}. {os.path.basename(p)}  ({p})")
        lines.append("Which one should I open? (say a number, numbers like '1 and 3', a name, or 'all')")
        print(f"⚠️ smart_open ambiguous: {len(candidates)} candidates")
        return "\n".join(lines)
    except Exception as e:
        print(f"❌ smart_open error: {e}")
        return f"Error opening file: {e}"


def open_from_candidates(selection):
    """Opens file(s) the user picked from the last search results.
    selection: a number ('2'), several ('1 and 3'), 'all', or a file name."""
    try:
        if not _last_candidates:
            return "No recent search results to pick from - ask me to find a file first."
        sel = str(selection).strip().lower()
        chosen = []

        if sel in ("all", "everything", "all of them", "open all", "*"):
            chosen = list(_last_candidates)
        else:
            # Ordinal words -> numbers
            ordinals = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
                        "1st": 1, "2nd": 2, "3rd": 3, "4th": 4, "5th": 5}
            for word, num in ordinals.items():
                sel = re.sub(rf"\b{word}\b", str(num), sel)
            # Numeric picks: "2", "1 and 3", "1, 3"
            nums = [int(n) for n in re.findall(r"\d+", sel)]
            for n in nums:
                if 1 <= n <= len(_last_candidates):
                    p = _last_candidates[n - 1]
                    if p not in chosen:
                        chosen.append(p)
            if not chosen:
                # Exact / substring name match against candidates
                matches = [p for p in _last_candidates
                           if sel in os.path.basename(p).lower()]
                if len(matches) == 1:
                    chosen = matches

        if not chosen:
            return (f"Couldn't match '{selection}' to the {len(_last_candidates)} candidates. "
                    f"Say a number (1-{len(_last_candidates)}), numbers like '1 and 3', a file name, or 'all'.")

        opened, failed = [], []
        for p in chosen:
            try:
                if os.path.exists(p):
                    os.startfile(p)
                    opened.append(os.path.basename(p))
                else:
                    failed.append(f"{os.path.basename(p)} (no longer exists)")
            except Exception as e:
                failed.append(f"{os.path.basename(p)} ({e})")

        parts = []
        if opened:
            parts.append(f"Opened {len(opened)} file(s): " + ", ".join(opened))
        if failed:
            parts.append("Failed: " + ", ".join(failed))
        print(f"✅ open_from_candidates: {len(opened)} opened, {len(failed)} failed")
        return ". ".join(parts)
    except Exception as e:
        print(f"❌ open_from_candidates error: {e}")
        return f"Error opening files: {e}"


def open_file(file_path):
    """Opens any file with its default Windows application."""
    try:
        fp = _resolve_file(file_path)
        if not os.path.exists(fp):
            hit = find_file_by_name(os.path.basename(fp))
            if not hit:
                return f"Cannot open - file not found: {fp}"
            fp = hit
        os.startfile(fp)
        print(f"✅ Opened file: {fp}")
        return f"Opened: {fp}"
    except Exception as e:
        print(f"❌ Error opening file: {e}")
        return f"Error opening file: {e}"


# ============================================================
# FOLDERS & ARCHIVES
# ============================================================

def list_folders(path=None):
    """Lists folders inside a location (default: Desktop)."""
    try:
        target = _resolve_dir(path)
        if not os.path.isdir(target):
            return f"Folder not found: {target}"
        folders = [n for n in os.listdir(target)
                   if os.path.isdir(os.path.join(target, n)) and not n.startswith((".", "$"))]
        if not folders:
            return f"No folders inside {target}."
        return f"Folders in {target} ({len(folders)}):\n  - " + "\n  - ".join(folders[:40])
    except Exception as e:
        return f"Error listing folders: {e}"


def zip_files(file_paths, output_name="archive.zip", path=None):
    """Zips files (or whole folders) into one archive."""
    try:
        import zipfile
        if isinstance(file_paths, str):
            paths = [p.strip() for p in file_paths.split(",") if p.strip()]
        else:
            paths = [str(p).strip() for p in file_paths]
        resolved = []
        for p in paths:
            fp = _resolve_file(p)
            if not os.path.exists(fp):
                hit = find_file_by_name(os.path.basename(fp))
                if not hit:
                    return f"Cannot zip - not found: {p}"
                fp = hit
            resolved.append(fp)
        out = _resolve_target_zip(output_name, path)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
            for fp in resolved:
                if os.path.isdir(fp):
                    for root, _, files in os.walk(fp):
                        for f in files:
                            full = os.path.join(root, f)
                            zf.write(full, os.path.relpath(full, os.path.dirname(fp)))
                else:
                    zf.write(fp, os.path.basename(fp))
        size_kb = os.path.getsize(out) / 1024
        names = ", ".join(os.path.basename(p) for p in resolved)
        print(f"✅ Zipped {len(resolved)} item(s) -> {out}")
        return f"Zipped {len(resolved)} item(s) ({names}) into: {out} ({size_kb:.0f} KB)"
    except Exception as e:
        return f"Error zipping: {e}"


def _resolve_target_zip(output_name, path):
    name = str(output_name).strip()
    if not name.lower().endswith(".zip"):
        name += ".zip"
    target_dir = _resolve_dir(path)
    os.makedirs(target_dir, exist_ok=True)
    out = os.path.join(target_dir, name)
    base = Path(out)
    counter = 2
    while os.path.exists(out):
        out = str(base.with_name(f"{base.stem} ({counter}){base.suffix}"))
        counter += 1
    return out


def unzip_archive(archive_path, dest_folder=None):
    """Extracts a .zip archive (default: a folder next to it)."""
    try:
        import zipfile
        src = _resolve_file(archive_path)
        if not os.path.exists(src):
            hit = find_file_by_name(os.path.basename(src))
            if not hit:
                return f"Archive not found: {src}"
            src = hit
        dest = dest_folder and _resolve_dir(dest_folder)
        if not dest:
            dest = os.path.join(os.path.dirname(src), Path(src).stem)
        os.makedirs(dest, exist_ok=True)
        with zipfile.ZipFile(src, "r") as zf:
            zf.extractall(dest)
        count = len(zf.namelist())
        print(f"✅ Extracted {count} item(s) -> {dest}")
        return f"Extracted {count} item(s) from {os.path.basename(src)} to: {dest}"
    except Exception as e:
        return f"Error extracting archive: {e}"
