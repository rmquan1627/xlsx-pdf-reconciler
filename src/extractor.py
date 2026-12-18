from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

from .models import ExcelRow, OCRMention, PDFPage, PDFRecord, PDFTable, SourceReference
from .normalizer import normalize_text


@dataclass
class TableColumnMapping:
    header_row_index: int | None
    name_columns: list[int]
    address_columns: list[int]
    serial_column: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "header_row_index": self.header_row_index,
            "has_header": self.header_row_index is not None,
            "name_columns": self.name_columns,
            "address_columns": self.address_columns,
            "serial_column": self.serial_column,
        }


@dataclass
class DocumentExtractionResult:
    records: list[PDFRecord]
    recognized_table_count: int
    manual_ocr_mapping_count: int
    unmapped_ocr_tables: list[PDFTable]
    mapping_warnings: list[str]


class Extractor:
    NAME_ALIASES = ("TENCOSO", "TENDONVI", "TENDOANHNGHIEP", "TENKHACHHANG")
    ADDRESS_ALIASES = ("DIACHI", "DIADIEM")

    def __init__(
        self,
        *,
        name_aliases: list[str] | None = None,
        address_aliases: list[str] | None = None,
    ) -> None:
        self.name_aliases = tuple(
            normalize_text(item) for item in (name_aliases or list(self.NAME_ALIASES)) if normalize_text(item)
        )
        self.address_aliases = tuple(
            normalize_text(item) for item in (address_aliases or list(self.ADDRESS_ALIASES)) if normalize_text(item)
        )

    @staticmethod
    def _cell(value: Any) -> str:
        return "" if value is None else re.sub(r"\s+", " ", str(value)).strip()

    @staticmethod
    def _serial(value: Any) -> bool:
        # OCR may retain brackets or vertical table rules around a serial number.
        # Accept punctuation wrappers, but never recover digits embedded in letters.
        return bool(re.fullmatch(r"[^\w]*\d{1,5}[^\w]*", Extractor._cell(value)))

    def infer_table_mapping(
        self, table: PDFTable, *, require_address: bool = True
    ) -> TableColumnMapping | None:
        if not table.rows:
            return None
        max_cols = max((len(row) for row in table.rows), default=0)
        if max_cols == 0:
            return None

        for header_index, row in enumerate(table.rows[:5]):
            headers = [normalize_text(self._cell(cell)) for cell in row]
            name_idx = next(
                (i for i, header in enumerate(headers) if any(alias in header for alias in self.name_aliases)),
                None,
            )
            address_idx = next(
                (i for i, header in enumerate(headers) if any(alias in header for alias in self.address_aliases)),
                None,
            )
            serial_idx = next(
                (i for i, header in enumerate(headers) if header in {"STT", "TT", "SOTT", "SO"}),
                None,
            )
            if name_idx is None:
                continue
            if address_idx is None or address_idx <= name_idx:
                if require_address:
                    continue
                return TableColumnMapping(
                    header_row_index=header_index,
                    name_columns=[name_idx],
                    address_columns=[],
                    serial_column=serial_idx,
                )
            # PDF tables may split one visually merged header across several cells.
            name_end = address_idx
            address_end = max_cols
            for idx in range(address_idx + 1, max_cols):
                next_header = normalize_text(self._cell(row[idx]) if idx < len(row) else "")
                if next_header:
                    address_end = idx
                    break
            return TableColumnMapping(
                header_row_index=header_index,
                name_columns=list(range(name_idx, name_end)),
                address_columns=list(range(address_idx, address_end)),
                serial_column=serial_idx,
            )
        return None

    @staticmethod
    def manual_ocr_mapping(
        table: PDFTable,
        *,
        name_column: int,
        address_column: int | None = None,
        serial_column: int | None = 0,
    ) -> TableColumnMapping:
        """Build a user-confirmed positional mapping for an OCR grid table."""
        if table.extraction_method != "ocr_grid":
            raise ValueError("Mapping theo vị trí cột chỉ áp dụng cho bảng OCR dạng lưới.")
        column_count = max((len(row) for row in table.rows), default=0)
        selected = [name_column]
        if address_column is not None:
            selected.append(address_column)
        if serial_column is not None:
            selected.append(serial_column)
        if any(index < 0 or index >= column_count for index in selected):
            raise ValueError(
                f"Chỉ số cột vượt phạm vi bảng OCR ({column_count} cột, đánh số từ 0)."
            )
        if name_column == serial_column:
            raise ValueError("Cột tên doanh nghiệp không thể trùng cột STT.")
        if address_column is not None and (
            address_column == name_column or (serial_column is not None and address_column == serial_column)
        ):
            raise ValueError("Cột địa chỉ phải khác cột tên và cột STT.")
        return TableColumnMapping(
            header_row_index=None,
            name_columns=[name_column],
            address_columns=[] if address_column is None else [address_column],
            serial_column=serial_column,
        )

    @staticmethod
    def infer_continuation_mapping(
        table: PDFTable,
        *,
        previous_mapping: TableColumnMapping | None,
        previous_signature: tuple[float, ...] | None,
        tolerance: float = 0.035,
    ) -> TableColumnMapping | None:
        """Reuse a prior OCR header only when the next page has the same grid."""
        if (
            table.extraction_method != "ocr_grid"
            or previous_mapping is None
            or previous_signature is None
            or table.grid_signature is None
            or len(table.grid_signature) != len(previous_signature)
        ):
            return None
        if any(abs(a - b) > tolerance for a, b in zip(table.grid_signature, previous_signature)):
            return None
        return TableColumnMapping(
            header_row_index=None,
            name_columns=list(previous_mapping.name_columns),
            address_columns=list(previous_mapping.address_columns),
            serial_column=previous_mapping.serial_column,
        )

    def infer_native_continuation_mapping(
        self,
        table: PDFTable,
        *,
        previous_mapping: TableColumnMapping | None,
        previous_column_count: int | None,
        previous_page_number: int | None,
    ) -> TableColumnMapping | None:
        """Conservatively reuse a native PDF table header on the next page.

        The continuation must occur on the immediately following PDF page.
        A one-column width drift is tolerated because pdfplumber sometimes
        emits a trailing fragment column; all mapped serial/name/address
        positions must still exist. One leading wrapped-address row is
        tolerated, but a numbered row with a plausible company name must
        appear among the first three non-empty rows.
        """
        if (
            table.extraction_method != "pdfplumber"
            or previous_mapping is None
            or previous_mapping.header_row_index is None
            or previous_mapping.serial_column is None
            or previous_column_count is None
            or previous_page_number is None
            or table.page_number != previous_page_number + 1
        ):
            return None

        column_count = max((len(row) for row in table.rows), default=0)
        # pdfplumber can expose an additional trailing fragment column on a
        # continuation page. Permit at most one column of width drift, but the
        # previously mapped serial/name/address positions must remain present.
        if abs(column_count - previous_column_count) > 1:
            return None

        nonempty_rows = [row for row in table.rows if any(self._cell(cell) for cell in row)]
        if not nonempty_rows:
            return None
        serial_column = previous_mapping.serial_column
        name_column = previous_mapping.name_columns[0] if previous_mapping.name_columns else None
        address_column = previous_mapping.address_columns[0] if previous_mapping.address_columns else None
        if (
            name_column is None
            or address_column is None
            or max(serial_column, name_column, address_column) >= column_count
        ):
            return None

        # A continuation page may start with one wrapped address fragment
        # from the previous page (blank serial/name), followed by the next
        # numbered company. Find a real serial+name row near the top instead
        # of requiring the first physical row to be a new record.
        first_data_row = None
        for candidate in nonempty_rows[:3]:
            if serial_column >= len(candidate) or name_column >= len(candidate):
                continue
            serial_value = self._cell(candidate[serial_column])
            name_value = self._cell(candidate[name_column])
            if self._serial(serial_value) and name_value and not self._serial(name_value):
                normalized_name = normalize_text(name_value)
                if normalized_name and not any(
                    alias in normalized_name
                    for alias in (*self.name_aliases, *self.address_aliases)
                ):
                    first_data_row = candidate
                    break
        if first_data_row is None:
            return None

        return TableColumnMapping(
            header_row_index=None,
            name_columns=list(previous_mapping.name_columns),
            address_columns=list(previous_mapping.address_columns),
            serial_column=previous_mapping.serial_column,
        )

    def extract_table_records(
        self,
        table: PDFTable,
        *,
        mapping: TableColumnMapping,
        include_address: bool = True,
    ) -> list[PDFRecord]:
        records: list[PDFRecord] = []
        if mapping.header_row_index is None:
            header: list[str | None] = []
            data_rows = table.rows
            first_data_row_number = 1
        else:
            header = table.rows[mapping.header_row_index]
            data_rows = table.rows[mapping.header_row_index + 1 :]
            first_data_row_number = mapping.header_row_index + 2

        current: dict[str, Any] | None = None
        current_sources: dict[str, SourceReference] = {}
        current_confidence: float | None = None
        serial_column = mapping.serial_column
        if serial_column is None and header:
            serial_column = next(
                (i for i, value in enumerate(header)
                 if normalize_text(self._cell(value)) in {"STT", "TT", "SOTT", "SO"}),
                None,
            )
        serial_column_exists = serial_column is not None

        def cells_for(row: list[str | None], columns: Iterable[int]) -> str:
            parts = [self._cell(row[idx]) for idx in columns if idx < len(row)]
            return " ".join(part for part in parts if part).strip()

        def cell_metadata(
            table_row_index: int, columns: Iterable[int]
        ) -> tuple[float | None, tuple[float, float, float, float] | None]:
            confidence_values: list[float] = []
            boxes: list[tuple[float, float, float, float]] = []
            if table.cell_confidences and table_row_index < len(table.cell_confidences):
                confidences = table.cell_confidences[table_row_index]
                confidence_values = [
                    confidences[idx]
                    for idx in columns
                    if idx < len(confidences) and confidences[idx] is not None
                ]
            if table.cell_bboxes and table_row_index < len(table.cell_bboxes):
                bboxes = table.cell_bboxes[table_row_index]
                boxes = [
                    bboxes[idx]
                    for idx in columns
                    if idx < len(bboxes) and bboxes[idx] is not None
                ]
            confidence = sum(confidence_values) / len(confidence_values) if confidence_values else None
            bbox = None
            if boxes:
                bbox = (
                    min(box[0] for box in boxes),
                    min(box[1] for box in boxes),
                    max(box[2] for box in boxes),
                    max(box[3] for box in boxes),
                )
            return confidence, bbox

        def source_for(
            field: str, table_row_index: int, row_number: int, columns: list[int]
        ) -> SourceReference:
            confidence, bbox = cell_metadata(table_row_index, columns)
            return SourceReference(
                source_type="pdf",
                file_name=table.file_name,
                page_number=table.page_number,
                table_index=table.table_index,
                table_row_number=row_number,
                bbox=bbox,
                extraction_method=table.extraction_method,
                engine=table.engine,
                confidence=confidence,
                bbox_coordinate_space="rotated_ocr_image_px" if bbox else None,
                rotation_degrees=table.rotation_degrees,
                flip_horizontal=table.flip_horizontal,
            )

        def flush() -> None:
            nonlocal current, current_sources, current_confidence
            if current and normalize_text(current.get("company_name")):
                records.append(
                    PDFRecord(
                        record_id=f"{table.file_name}:p{table.page_number}:t{table.table_index}:r{len(records) + 1}",
                        file_name=table.file_name,
                        page_number=table.page_number,
                        fields=current,
                        sources=current_sources,
                        extraction_method=table.extraction_method,
                        confidence=current_confidence,
                    )
                )
            current = None
            current_sources = {}
            current_confidence = None

        for row_offset, row in enumerate(data_rows):
            row_number = first_data_row_number + row_offset
            table_row_index = row_number - 1
            name_value = cells_for(row, mapping.name_columns)
            address_value = cells_for(row, mapping.address_columns) if include_address else ""
            if not name_value and not address_value:
                continue

            has_serial = bool(
                serial_column is not None
                and serial_column < len(row)
                and self._serial(row[serial_column])
            )
            if table.extraction_method == "ocr_grid" and serial_column_exists and not has_serial:
                # OCR grid rows are physical table rows. Header-like/group rows without
                # a serial number are not appended to the preceding company name.
                continue

            normalized_name = normalize_text(name_value)
            if not normalized_name or self._serial(name_value):
                # Some official appendices place a column-number legend row
                # like (1), (2), (4) immediately below the header. It must not
                # become a fake company record.
                continue
            if any(alias in normalized_name for alias in (*self.name_aliases, *self.address_aliases)):
                continue

            starts_record = bool(name_value) and (has_serial if serial_column_exists else True)
            if starts_record:
                flush()
                current = {"company_name": name_value}
                if include_address:
                    current["address"] = address_value
                current_confidence, _ = cell_metadata(table_row_index, mapping.name_columns)
                current_sources = {
                    "company_name": source_for(
                        "company_name", table_row_index, row_number, mapping.name_columns
                    )
                }
                if include_address:
                    current_sources["address"] = source_for(
                        "address", table_row_index, row_number, mapping.address_columns
                    )
                continue

            # Native text tables can split wrapped records across physical rows.
            if current is not None:
                if name_value:
                    current["company_name"] = f"{current.get('company_name', '')} {name_value}".strip()
                if include_address and address_value:
                    current["address"] = f"{current.get('address', '')} {address_value}".strip()

        flush()
        return records

    def extract_document_tables(
        self,
        tables: list[PDFTable],
        *,
        require_address: bool = False,
        manual_ocr_mapping: dict[str, Any] | None = None,
    ) -> DocumentExtractionResult:
        """Map and extract all tables from one PDF using conservative continuation rules.

        `manual_ocr_mapping`, when provided, is an already user-confirmed,
        zero-based mapping with `name_column`, optional `address_column`, and
        optional `serial_column` keys. Native tables always require an address
        column to establish the company/address table schema; OCR may be
        name-only when address comparison is disabled.
        """
        ordered_tables = sorted(tables, key=lambda item: (item.page_number, item.table_index))
        ocr_header_mappings: list[tuple[tuple[float, ...], TableColumnMapping]] = []
        for table in ordered_tables:
            if table.extraction_method != "ocr_grid" or table.grid_signature is None:
                continue
            inferred = self.infer_table_mapping(table, require_address=require_address)
            if inferred is not None and inferred.header_row_index is not None:
                ocr_header_mappings.append((table.grid_signature, inferred))

        records: list[PDFRecord] = []
        recognized_table_count = 0
        manual_ocr_mapping_count = 0
        mapped_ocr_table_ids: set[int] = set()
        mapping_warnings: list[str] = []
        native_template: TableColumnMapping | None = None
        native_column_count: int | None = None
        native_page_number: int | None = None

        for table in ordered_tables:
            mapping: TableColumnMapping | None = None
            if table.extraction_method == "ocr_grid" and manual_ocr_mapping is not None:
                try:
                    mapping = self.manual_ocr_mapping(table, **manual_ocr_mapping)
                    manual_ocr_mapping_count += 1
                except (TypeError, ValueError) as exc:
                    mapping_warnings.append(
                        f"{table.file_name}, trang {table.page_number}: mapping OCR thủ công không hợp lệ ({exc})."
                    )
            else:
                mapping = self.infer_table_mapping(
                    table,
                    require_address=require_address or table.extraction_method != "ocr_grid",
                )

            if (
                mapping is not None
                and table.extraction_method == "pdfplumber"
                and mapping.header_row_index is not None
            ):
                native_template = mapping
                native_column_count = max((len(row) for row in table.rows), default=0)
                native_page_number = table.page_number
            elif mapping is None and table.extraction_method == "pdfplumber":
                mapping = self.infer_native_continuation_mapping(
                    table,
                    previous_mapping=native_template,
                    previous_column_count=native_column_count,
                    previous_page_number=native_page_number,
                )
                if mapping is not None:
                    native_page_number = table.page_number
                    native_column_count = max((len(row) for row in table.rows), default=0)

            if mapping is None and table.extraction_method == "ocr_grid":
                for signature, candidate_mapping in ocr_header_mappings:
                    mapping = self.infer_continuation_mapping(
                        table,
                        previous_mapping=candidate_mapping,
                        previous_signature=signature,
                    )
                    if mapping is not None:
                        break

            if mapping is None:
                continue

            table_records = self.extract_table_records(table, mapping=mapping, include_address=True)
            records.extend(table_records)
            recognized_table_count += 1
            if table.extraction_method == "ocr_grid" and table_records:
                mapped_ocr_table_ids.add(id(table))

        unmapped_ocr_tables = [
            table
            for table in ordered_tables
            if table.extraction_method == "ocr_grid" and id(table) not in mapped_ocr_table_ids
        ]
        return DocumentExtractionResult(
            records=records,
            recognized_table_count=recognized_table_count,
            manual_ocr_mapping_count=manual_ocr_mapping_count,
            unmapped_ocr_tables=unmapped_ocr_tables,
            mapping_warnings=mapping_warnings,
        )

    def find_ocr_mentions(
        self,
        excel_rows: list[ExcelRow],
        *,
        excel_key_column: str,
        pages: list[PDFPage],
    ) -> list[OCRMention]:
        mentions: list[OCRMention] = []
        for row in excel_rows:
            expected = row.values.get(excel_key_column)
            key = normalize_text(expected)
            if not key:
                continue
            for page in pages:
                if page.extraction_method not in {"ocr", "ocr_error"} or not page.text:
                    continue
                normalized, offsets = self._normalized_with_offsets(page.text)
                start = normalized.find(key)
                if start < 0 or not offsets:
                    continue
                end = start + len(key)
                raw_start = offsets[start]
                raw_end = offsets[min(end - 1, len(offsets) - 1)] + 1
                snippet = page.text[max(0, raw_start - 80) : min(len(page.text), raw_end + 80)]
                mentions.append(
                    OCRMention(
                        searched_value=str(expected),
                        raw_snippet=snippet,
                        source=SourceReference(
                            source_type="pdf",
                            file_name=page.file_name,
                            page_number=page.page_number,
                            extraction_method="ocr_page_text_candidate",
                            engine=page.ocr_engine,
                            confidence=page.ocr_confidence,
                        ),
                    )
                )
        return mentions

    @staticmethod
    def _normalized_with_offsets(text: str) -> tuple[str, list[int]]:
        import unicodedata

        normalized_chars: list[str] = []
        offsets: list[int] = []
        for index, char in enumerate(text):
            decomposed = unicodedata.normalize("NFKD", char)
            for part in decomposed:
                if unicodedata.combining(part):
                    continue
                if part.isalnum():
                    normalized_chars.append(part.upper())
                    offsets.append(index)
        return "".join(normalized_chars), offsets
