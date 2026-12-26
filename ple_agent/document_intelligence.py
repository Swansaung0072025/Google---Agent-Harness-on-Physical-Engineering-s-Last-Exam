"""Document intelligence: PDF, spreadsheet, text, and drawing inspection.

Extracts text and metadata from project files without assuming structure.
Files live inside the task container, so bytes arrive through the serve
protocol and are parsed in memory. Every extraction records the source file,
the page/sheet reference, and the method for traceability.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

TEXT_EXTS = (
    ".txt", ".md", ".rst", ".eml", ".msg", ".json", ".yaml", ".yml",
    ".csv", ".py", ".log", ".ini", ".cfg", ".html", ".xml",
)


@dataclass
class ExtractionResult:
    file_path: str
    file_type: str
    pages: int | None
    text: str
    method: str  # "pypdf", "openpyxl", "utf-8", etc.
    ok: bool
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class DocumentIntelligence:
    """Reads and extracts text from project documents."""

    # ------------------------------------------------------------------ #
    # In-memory entry point (used by the orchestrator)
    # ------------------------------------------------------------------ #
    def extract_bytes(self, path: str, data: bytes) -> ExtractionResult:
        ext = Path(path).suffix.lower()
        if ext == ".pdf":
            return self._pdf(data, path)
        if ext in (".xlsx", ".xlsm"):
            return self._xlsx(data, path)
        if ext in TEXT_EXTS:
            return self._text(data, path)
        return ExtractionResult(path, "other", None, "", "unsupported", False,
                                f"unsupported extension {ext}")

    def _text(self, data: bytes, path: str) -> ExtractionResult:
        text = data.decode("utf-8", "replace")
        return ExtractionResult(path, "text", None, text, "utf-8", True)

    def _pdf(self, data: bytes, path: str) -> ExtractionResult:
        try:
            from PyPDF2 import PdfReader  # type: ignore
        except ImportError:
            return ExtractionResult(path, "pdf", None, "", "pypdf-unavailable", False,
                                    "PyPDF2 not installed")
        try:
            reader = PdfReader(io.BytesIO(data))
            parts: list[str] = []
            empty_pages = 0
            for i, page in enumerate(reader.pages):
                try:
                    text = page.extract_text() or ""
                except Exception:  # noqa: BLE001
                    text = ""
                if text.strip():
                    parts.append(f"\n--- page {i + 1} ---\n{text}")
                else:
                    empty_pages += 1
            metadata: dict[str, Any] = {}
            try:
                if reader.metadata:
                    metadata = {str(k): str(v) for k, v in reader.metadata.items()}
            except Exception:  # noqa: BLE001
                pass
            metadata["pages"] = len(reader.pages)
            metadata["pages_without_text"] = empty_pages
            return ExtractionResult(path, "pdf", len(reader.pages), "\n".join(parts),
                                    "pypdf", True, None, metadata)
        except Exception as exc:  # noqa: BLE001
            return ExtractionResult(path, "pdf", None, "", "pypdf", False, str(exc))

    def _xlsx(self, data: bytes, path: str) -> ExtractionResult:
        try:
            import openpyxl  # type: ignore
        except ImportError:
            return ExtractionResult(path, "spreadsheet", None, "", "openpyxl-unavailable",
                                    False, "openpyxl not installed")
        try:
            wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
            parts: list[str] = []
            if wb.defined_names:
                names = []
                for name in wb.defined_names:
                    try:
                        names.append(f"{name}: {wb.defined_names[name].attr_text}")
                    except Exception:  # noqa: BLE001
                        names.append(str(name))
                if names:
                    parts.append("--- named ranges ---\n" + "\n".join(names))
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                parts.append(f"\n--- sheet: {sheet_name} ---")
                for row_idx, row in enumerate(ws.iter_rows(values_only=True), start=1):
                    cells = [str(c) for c in row if c is not None and str(c) != ""]
                    if cells:
                        parts.append(f"r{row_idx}: " + " | ".join(cells))
                    if row_idx > 5000:
                        parts.append("[sheet truncated at 5000 rows]")
                        break
            metadata = {"sheets": list(wb.sheetnames)}
            return ExtractionResult(path, "spreadsheet", None, "\n".join(parts),
                                    "openpyxl", True, None, metadata)
        except Exception as exc:  # noqa: BLE001
            return ExtractionResult(path, "spreadsheet", None, "", "openpyxl", False, str(exc))

    # ------------------------------------------------------------------ #
    # Path entry points (local files; kept for tooling and tests)
    # ------------------------------------------------------------------ #
    def read_file(self, path: str) -> ExtractionResult:
        try:
            return self.extract_bytes(path, Path(path).read_bytes())
        except Exception as exc:  # noqa: BLE001
            return ExtractionResult(path, "other", None, "", "filesystem", False, str(exc))


__all__ = ["DocumentIntelligence", "ExtractionResult"]
