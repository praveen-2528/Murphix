"""
Murphix File Conversion
========================
PDF creation and conversion tools for the agent:
  - create_pdf    : text -> brand new PDF
  - text_to_pdf   : .txt/.md file -> PDF
  - word_to_pdf   : .docx -> PDF
  - merge_pdfs    : combine multiple PDFs into one
"""

import os
import re
from pathlib import Path

import modules.file_management as fm


def _sanitize(text: str) -> str:
    """FPDF core fonts are latin-1 only - replace unsupported chars."""
    return str(text).encode("latin-1", "replace").decode("latin-1")


def _pdf_from_lines(lines, title=None):
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()
    if title:
        pdf.set_font("Arial", "B", 15)
        pdf.multi_cell(0, 9, _sanitize(title))
        pdf.ln(3)
    pdf.set_font("Arial", size=11)
    for line in lines:
        line = line.rstrip()
        if line == "":
            pdf.ln(5)
            continue
        try:
            pdf.multi_cell(0, 6, _sanitize(line))
        except Exception:
            pdf.multi_cell(0, 6, _sanitize(line.encode("ascii", "replace").decode()))
    return pdf


def _resolve_target(file_name, path):
    name = str(file_name).strip()
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    target_dir = fm._resolve_dir(path)
    os.makedirs(target_dir, exist_ok=True)
    return fm._unique_path(os.path.join(target_dir, name))


def create_pdf(file_name, content="", path=None, title=None):
    """Creates a brand-new PDF from text content (default: Desktop)."""
    try:
        out = _resolve_target(file_name, path)
        pdf = _pdf_from_lines(str(content).splitlines(), title=title)
        pdf.output(out)
        size_kb = os.path.getsize(out) / 1024
        print(f"✅ PDF created: {out}")
        return f"PDF created: {out} ({size_kb:.1f} KB, {len(str(content))} characters)"
    except Exception as e:
        print(f"❌ create_pdf error: {e}")
        return f"Error creating PDF: {e}"


def text_to_pdf(text_file_path, pdf_name=None, path=None):
    """Converts a .txt or .md file into a PDF next to it (or at 'path')."""
    try:
        src = fm._resolve_file(text_file_path)
        if not os.path.exists(src):
            hit = fm.find_file_by_name(os.path.basename(src))
            if not hit:
                return f"Cannot convert - file not found: {src}"
            src = hit
        with open(src, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        out_name = pdf_name or (Path(src).stem + ".pdf")
        out = _resolve_target(out_name, path or os.path.dirname(src))
        pdf = _pdf_from_lines(content.splitlines(), title=Path(src).stem)
        pdf.output(out)
        print(f"✅ Converted {src} -> {out}")
        return f"PDF created from {os.path.basename(src)}: {out}"
    except Exception as e:
        print(f"❌ text_to_pdf error: {e}")
        return f"Error converting to PDF: {e}"


def word_to_pdf(docx_path, pdf_name=None, path=None):
    """Converts a .docx document into a PDF (paragraphs + tables)."""
    try:
        src = fm._resolve_file(docx_path)
        if not os.path.exists(src):
            hit = fm.find_file_by_name(os.path.basename(src))
            if not hit:
                return f"Cannot convert - file not found: {src}"
            src = hit
        if not src.lower().endswith(".docx"):
            return f"'{os.path.basename(src)}' is not a .docx file."
        from docx import Document
        doc = Document(src)
        lines = [p.text for p in doc.paragraphs]
        for table in doc.tables[:20]:
            for row in table.rows:
                lines.append(" | ".join(c.text for c in row.cells))
        out_name = pdf_name or (Path(src).stem + ".pdf")
        out = _resolve_target(out_name, path or os.path.dirname(src))
        pdf = _pdf_from_lines(lines, title=Path(src).stem)
        pdf.output(out)
        print(f"✅ Converted {src} -> {out}")
        return f"PDF created from {os.path.basename(src)}: {out}"
    except Exception as e:
        print(f"❌ word_to_pdf error: {e}")
        return f"Error converting DOCX to PDF: {e}"


def merge_pdfs(file_paths, output_name="merged.pdf", path=None):
    """Merges 2+ PDFs into one. file_paths: list of paths or comma-separated names."""
    try:
        if isinstance(file_paths, str):
            paths = [p.strip() for p in file_paths.split(",") if p.strip()]
        else:
            paths = [str(p).strip() for p in file_paths]
        resolved = []
        for p in paths:
            fp = fm._resolve_file(p)
            if not os.path.exists(fp):
                hit = fm.find_file_by_name(os.path.basename(fp))
                if not hit:
                    return f"Cannot merge - not found: {p}"
                fp = hit
            if not fp.lower().endswith(".pdf"):
                return f"'{os.path.basename(fp)}' is not a PDF."
            resolved.append(fp)
        if len(resolved) < 2:
            return "Need at least 2 PDFs to merge."
        import fitz
        merged = fitz.open()
        for fp in resolved:
            with fitz.open(fp) as src:
                merged.insert_pdf(src)
        out = _resolve_target(output_name, path)
        merged.save(out)
        merged.close()
        names = ", ".join(os.path.basename(p) for p in resolved)
        print(f"✅ Merged {len(resolved)} PDFs -> {out}")
        return f"Merged {len(resolved)} PDFs ({names}) into: {out}"
    except Exception as e:
        print(f"❌ merge_pdfs error: {e}")
        return f"Error merging PDFs: {e}"


# ============================================================
# PDF EXTRAS
# ============================================================

def pdf_info(file_path):
    """Page count, size and metadata of a PDF."""
    try:
        fp = fm._resolve_file(file_path)
        if not os.path.exists(fp):
            hit = fm.find_file_by_name(os.path.basename(fp))
            if not hit:
                return f"File not found: {fp}"
            fp = hit
        import fitz
        with fitz.open(fp) as doc:
            meta = doc.metadata or {}
            size_kb = os.path.getsize(fp) / 1024
            return (
                f"{os.path.basename(fp)}\n"
                f"  Pages: {len(doc)}\n"
                f"  Size: {size_kb:.0f} KB\n"
                f"  Title: {meta.get('title') or '(none)'}\n"
                f"  Author: {meta.get('author') or '(none)'}"
            )
    except Exception as e:
        return f"Error reading PDF info: {e}"


def extract_pdf_pages(file_path, pages, output_name=None, path=None):
    """Extracts pages into a new PDF. pages: '3-5' or '1,3,5' or mixed."""
    try:
        import fitz
        fp = fm._resolve_file(file_path)
        if not os.path.exists(fp):
            hit = fm.find_file_by_name(os.path.basename(fp))
            if not hit:
                return f"File not found: {fp}"
            fp = hit
        # parse page spec
        total = fitz.open(fp).page_count
        wanted = set()
        for part in str(pages).split(","):
            part = part.strip()
            if "-" in part:
                a, b = part.split("-")
                wanted.update(range(int(a) - 1, min(int(b), total)))
            elif part.isdigit() and 1 <= int(part) <= total:
                wanted.add(int(part) - 1)
        if not wanted:
            return f"No valid pages in '{pages}' (document has {total} pages)."
        out_name = output_name or (Path(fp).stem + f"_pages_{str(pages).replace(', ', '_')}.pdf")
        out = _resolve_target(out_name, path or os.path.dirname(fp))
        src = fitz.open(fp)
        new = fitz.open()
        for i in sorted(wanted):
            new.insert_pdf(src, from_page=i, to_page=i)
        new.save(out)
        new.close()
        src.close()
        picked = ", ".join(str(i + 1) for i in sorted(wanted))
        print(f"✅ Extracted pages -> {out}")
        return f"Extracted pages ({picked}) to: {out}"
    except Exception as e:
        return f"Error extracting pages: {e}"


def pdf_to_word(file_path, output_name=None, path=None):
    """Converts a PDF's text into an editable .docx."""
    try:
        import fitz
        fp = fm._resolve_file(file_path)
        if not os.path.exists(fp):
            hit = fm.find_file_by_name(os.path.basename(fp))
            if not hit:
                return f"File not found: {fp}"
            fp = hit
        text = ""
        with fitz.open(fp) as doc:
            for page in doc:
                text += page.get_text() + "\n"
        if not text.strip():
            return "No extractable text (scanned/image PDF needs OCR - not supported yet)."
        from docx import Document
        doc = Document()
        for line in text.splitlines():
            doc.add_paragraph(line)
        out_name = output_name or (Path(fp).stem + ".docx")
        out_dir = fm._resolve_dir(path) if path else os.path.dirname(fp)
        out = os.path.join(out_dir, out_name if out_name.lower().endswith(".docx") else out_name + ".docx")
        doc.save(out)
        print(f"✅ PDF -> Word: {out}")
        return f"Converted to editable Word doc: {out}"
    except Exception as e:
        return f"Error converting PDF to Word: {e}"
