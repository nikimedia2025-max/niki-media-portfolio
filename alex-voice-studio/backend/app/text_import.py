"""Script import from TXT and DOCX files."""

from __future__ import annotations

import io
from pathlib import Path

SUPPORTED_SCRIPT_TYPES = {".txt", ".md", ".docx"}


class ImportErrorBadFile(ValueError):
    pass


def decode_text(data: bytes) -> str:
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16")
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ImportErrorBadFile("Could not decode text file")


def docx_to_text(data: bytes) -> str:
    try:
        import docx  # python-docx  # noqa: PLC0415
    except ImportError as exc:  # pragma: no cover
        raise ImportErrorBadFile("python-docx is not installed") from exc
    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise ImportErrorBadFile(f"Not a valid .docx file: {exc}") from exc
    blocks: list[str] = []
    for para in document.paragraphs:
        text = para.text.strip()
        if text:
            blocks.append(text)
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                blocks.append(" ".join(cells))
    return "\n\n".join(blocks)


def extract_script(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_SCRIPT_TYPES:
        raise ImportErrorBadFile(f"Unsupported script type {suffix or '(none)'}; use .txt or .docx")
    if suffix == ".docx":
        return docx_to_text(data)
    return decode_text(data).replace("\r\n", "\n")
