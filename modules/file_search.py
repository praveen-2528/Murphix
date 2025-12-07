import os
import json
from modules.file_management import open_file

def search_files(query):
    """Search file_summary.json for files by name, type, summary, label, or metadata. Returns a list of entry dicts."""
    summary_file = os.path.join(os.path.dirname(__file__), '..', 'file_summary.json')
    results = []
    query = query.lower()
    with open(summary_file, encoding='utf-8') as f:
        data = json.load(f)
        for entry in data:
            if any(query in str(entry.get(field, '')).lower() for field in ['name', 'path', 'type', 'summary', 'label', 'metadata']):
                results.append(entry)
    return results

def search_and_open_files(query):
    """Search for files and open them if 1 or 2 matches, else return the list of entry dicts for UI selection."""
    matches = search_files(query)
    if len(matches) == 0:
        return []
    elif len(matches) <= 2:
        for entry in matches:
            open_file(entry['path'])
        return []
    else:
        return matches

# Alias for AI function call compatibility
search_file = search_and_open_files 