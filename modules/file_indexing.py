import os
import csv
import mimetypes
from pathlib import Path
import json

from docx import Document
import PyPDF2

# Supported file types (extend as needed)
SUPPORTED_EXTENSIONS = {
    '.txt': 'text/plain',
    '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    '.doc': 'application/msword',
    '.pdf': 'application/pdf',
    '.pptx': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    '.ppt': 'application/vnd.ms-powerpoint',
    '.jpg': 'image/jpeg',
    '.jpeg': 'image/jpeg',
    '.png': 'image/png',
    '.bmp': 'image/bmp',
    '.gif': 'image/gif'
}

def extract_snippet(filepath, ext):
    try:
        if ext == '.txt':
            with open(filepath, 'r', encoding='utf-8') as f:
                return f.read(200)
        elif ext == '.docx':
            doc = Document(filepath)
            return ' '.join([p.text for p in doc.paragraphs])[:200]
        elif ext == '.pdf':
            with open(filepath, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                if reader.pages:
                    return reader.pages[0].extract_text()[:200]
    except:
        return ''
    return ''

def index_files_windows(start_dir='C:\\', output_file='index.csv'):
    with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(['Path', 'Type', 'Snippet'])

        for root, _, files in os.walk(start_dir):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in SUPPORTED_EXTENSIONS:
                    full_path = os.path.join(root, file)
                    ftype = SUPPORTED_EXTENSIONS[ext]
                    snippet = extract_snippet(full_path, ext)
                    writer.writerow([full_path, ftype, snippet])
                    print(f"Indexed: {full_path}")

def search_indexed_files(query):
    """Search indexed files by name, type, or summary using file_summary.json. Returns a list of matching file paths."""
    summary_file = os.path.join(os.path.dirname(__file__), '..', 'file_summary.json')
    results = []
    query = query.lower()
    with open(summary_file, encoding='utf-8') as f:
        data = json.load(f)
        for entry in data:
            if (
                query in entry.get('path', '').lower() or
                query in entry.get('name', '').lower() or
                query in entry.get('type', '').lower() or
                query in entry.get('summary', '').lower()
            ):
                results.append(entry.get('path'))
    return results

if __name__ == "__main__":
    index_files_windows()
