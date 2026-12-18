from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.models import ExcelSheetData


@dataclass(frozen=True)
class ReconciliationRequest:
    """User-approved input contract for one Excel-to-many-PDF job."""

    source_xlsx: bytes
    excel_data: ExcelSheetData
    key_column: str
    address_column: str
    pdf_bytes_by_name: dict[str, bytes]
    route_mapping: dict[str, list[str]]
    render_dpi: int = 150
    ocr_threshold: float = 0.80
    page_segmentation_mode: int = 11
    auto_detect_orientation: bool = True
    ocr_service: Any = None
    fuzzy_cutoff: int = 85
    manual_ocr_mappings: dict[str, dict[str, Any]] = field(default_factory=dict)
    address_resolver: Any = None

    def validate(self) -> None:
        if not self.source_xlsx:
            raise ValueError("Workbook nguồn đang trống.")
        if not self.key_column or not self.address_column:
            raise ValueError("Phải xác nhận cột tên công ty và địa chỉ.")
        if self.key_column == self.address_column:
            raise ValueError("Cột tên công ty và địa chỉ phải khác nhau.")
        if not self.pdf_bytes_by_name:
            raise ValueError("Cần tải ít nhất một PDF.")
        if self.render_dpi < 72 or self.render_dpi > 600:
            raise ValueError("render_dpi phải nằm trong khoảng 72–600.")
        if not 0 <= self.ocr_threshold <= 1:
            raise ValueError("ocr_threshold phải nằm trong khoảng 0–1.")
        if not 0 <= self.fuzzy_cutoff <= 100:
            raise ValueError("fuzzy_cutoff phải nằm trong khoảng 0–100.")


@dataclass
class ReconciliationResponse:
    """Application-level result returned to the presentation layer."""

    output_bytes: bytes
    details: list[Any]
    pdf_summaries: list[dict[str, Any]]
    warnings: list[str]
    route_summaries: list[dict[str, Any]]
