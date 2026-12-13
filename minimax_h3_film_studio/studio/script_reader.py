from __future__ import annotations
from pathlib import Path


def extract_read_only_preview(path: Path) -> str:
    """Extract a display-only preview. The original imported bytes are never edited."""
    suffix = path.suffix.lower()
    try:
        if suffix in {".txt", ".md", ".fountain", ".fdx", ".csv"}:
            return path.read_text(encoding="utf-8", errors="replace")
        if suffix == ".docx":
            from docx import Document
            doc = Document(str(path))
            return "\n".join(p.text for p in doc.paragraphs)
        if suffix == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(path))
            return "\n\n".join(page.extract_text() or "" for page in reader.pages)
        return f"Preview not available for {suffix}. Original file is stored unchanged."
    except Exception as exc:
        return f"Preview extraction failed ({exc}). The original file is stored unchanged."
