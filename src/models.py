from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal


@dataclass(frozen=True)
class SourceReference:
    source_type: Literal["xlsx", "pdf"]
    file_name: str
    sheet_name: str | None = None
    row_number: int | None = None
    column_name: str | None = None
    page_number: int | None = None
    table_index: int | None = None
    table_row_number: int | None = None
    bbox: tuple[float, float, float, float] | None = None
    extraction_method: str | None = None
    engine: str | None = None
    confidence: float | None = None
    bbox_coordinate_space: str | None = None
    rotation_degrees: int | None = None
    flip_horizontal: bool | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ExcelRow:
    row_number: int
    values: dict[str, Any]
    sources: dict[str, SourceReference]


@dataclass
class ExcelSheetData:
    file_name: str
    sheet_name: str
    header_row: int
    columns: list[str]
    rows: list[ExcelRow]


@dataclass
class OCRWord:
    text: str
    confidence: float | None
    bbox: tuple[float, float, float, float] | None = None


@dataclass
class OCRResult:
    text: str
    words: list[OCRWord]
    engine: str
    mean_confidence: float | None
    rotation_applied: int = 0
    flip_horizontal: bool = False


@dataclass
class PDFPage:
    file_name: str
    page_number: int
    text: str
    extraction_method: str
    native_text_chars: int
    ocr_engine: str | None = None
    ocr_confidence: float | None = None
    ocr_words: list[OCRWord] = field(default_factory=list)
    ocr_rotation_degrees: int | None = None
    ocr_orientation_retried: bool = False
    ocr_flip_horizontal: bool = False
    error: str | None = None

    @property
    def source(self) -> SourceReference:
        return SourceReference(
            source_type="pdf",
            file_name=self.file_name,
            page_number=self.page_number,
            extraction_method=self.extraction_method,
            engine=self.ocr_engine,
            confidence=self.ocr_confidence,
            rotation_degrees=self.ocr_rotation_degrees,
            flip_horizontal=self.ocr_flip_horizontal,
        )


@dataclass
class PDFTable:
    file_name: str
    page_number: int
    table_index: int
    rows: list[list[str | None]]
    extraction_method: str = "pdfplumber"
    engine: str | None = None
    cell_confidences: list[list[float | None]] | None = None
    cell_bboxes: list[list[tuple[float, float, float, float] | None]] | None = None
    grid_signature: tuple[float, ...] | None = None
    rotation_degrees: int | None = None
    flip_horizontal: bool = False


@dataclass
class PDFDocumentData:
    file_name: str
    page_count: int
    pages: list[PDFPage]
    tables: list[PDFTable]
    warnings: list[str] = field(default_factory=list)


@dataclass
class PDFRecord:
    record_id: str
    file_name: str
    page_number: int
    fields: dict[str, Any]
    sources: dict[str, SourceReference]
    extraction_method: str = "pdfplumber"
    confidence: float | None = None


@dataclass
class OCRMention:
    searched_value: str
    raw_snippet: str
    source: SourceReference


@dataclass
class ReconciliationDetail:
    row_id: str
    excel_key_raw: Any
    pdf_key_raw: Any
    field_name: str
    excel_raw_value: Any
    pdf_raw_value: Any
    excel_normalized_value: Any
    pdf_normalized_value: Any
    status: str
    reason: str
    excel_source: SourceReference | None = None
    pdf_source: SourceReference | None = None
    match_method: str | None = None
    confidence: float | None = None
    suggested_candidates: list[dict[str, Any]] = field(default_factory=list)
    route_region: str | None = None
    routed_pdf_files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.excel_source:
            data["excel_source"] = self.excel_source.to_dict()
        if self.pdf_source:
            data["pdf_source"] = self.pdf_source.to_dict()
        return data


@dataclass
class ReconciliationResult:
    details: list[ReconciliationDetail]
    excel_file_name: str
    pdf_file_names: list[str]
    sheet_name: str
    run_timestamp: str

    def counts(self) -> dict[str, int]:
        result: dict[str, int] = {}
        for item in self.details:
            result[item.status] = result.get(item.status, 0) + 1
        return result
