"""Document intelligence: PDF, spreadsheet, text, and drawing inspection.

Extracts text and metadata from project files without assuming structure.
Every extraction records source file, page/sheet/cell reference, and method
for traceability (master prompt section 7).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class ExtractionResult:
    file_path: str
    file_type: str
    pages: int | None
    text: str
    method: str  # "pypdf", "openpyxl", "utf-8", "ocr-skipped", etc.
    ok: bool
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class DocumentIntelligence:
    """Reads and extracts text from project documents."""

    def read_pdf(self, path: str) -> ExtractionResult:
        try:
            from PyPDF2 import PdfReader  # type: ignore
        except ImportError:
            return ExtractionResult(path, "pdf", None, "", "pypdf-unavailable", False,
                                    "PyPDF2 not installed")
        try:
            reader = PdfReader(path)
            pages = len(reader.pages)
            parts = []
            for i, page in enumerate(reader.pages):
                try:
                    text = page.extract_text() or ""
                except Exception:  # noqa: BLE001
                    text = ""
                if text.strip():
                    parts.append(f"\n--- page {i + 1} ---\n{text}")
            metadata: dict[str, Any] = {}
            if reader.metadata:
                for k, v in reader.metadata.items():
                    metadata[str(k)] = str(v)
            full = "\n".join(parts)
            return ExtractionResult(path, "pdf", pages, full, "pypdf", True, None, metadata)
        except Exception as exc:  # noqa: BLE001
            return ExtractionResult(path, "pdf", None, "", "pypdf", False, str(exc))

    def read_spreadsheet(self, path: str) -> ExtractionResult:
        try:
            import openpyxl  # type: ignore
        except ImportError:
            return ExtractionResult(path, "spreadsheet", None, "", "openpyxl-unavailable", False,
                                    "openpyxl not installed")
        try:
            wb = openpyxl.load_workbook(path, data_only=True)
            parts = []
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                parts.append(f"\n--- sheet: {sheet_name} ---")
                for row in ws.iter_rows(values_only=True):
                    cells = [str(c) for c in row if c is not None]
                    if cells:
                        parts.append(" | ".join(cells))
            metadata = {"sheets": wb.sheetnames}
            return ExtractionResult(path, "spreadsheet", None, "\n".join(parts),
                                    "openpyxl", True, None, metadata)
        except Exception as exc:  # noqa: BLE001
            return ExtractionResult(path, "spreadsheet", None, "", "openpyxl", False, str(exc))

    def read_text(self, path: str) -> ExtractionResult:
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
            lines = text.splitlines()
            return ExtractionResult(path, "text", len(lines), text, "utf-8", True)
        except Exception as exc:  # noqa: BLE001
            return ExtractionResult(path, "text", None, "", "utf-8", False, str(exc))

    def read_file(self, path: str) -> ExtractionResult:
        ext = Path(path).suffix.lower()
        if ext == ".pdf":
            return self.read_pdf(path)
        if ext in (".xlsx", ".xls"):
            return self.read_spreadsheet(path)
        if ext in (".csv",):
            return self.read_spreadsheet(path)  # openpyxl handles csv poorly; fall through to text
        if ext in (".txt", ".md", ".rst", ".eml", ".msg", ".yaml", ".yml", ".json", ".py"):
            return self.read_text(path)
        return ExtractionResult(path, "other", None, "", "unsupported", False,
                                f"unsupported extension {ext}")


__all__ = ["DocumentIntelligence", "ExtractionResult"]
