from __future__ import annotations

from copy import copy
from datetime import datetime
from io import BytesIO
from typing import Any

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .models import ReconciliationDetail


class ExcelResultWriteError(RuntimeError):
    """Raised when reconciliation results cannot be written to the source workbook copy."""


class ExcelResultWriter:
    """Append reconciliation columns to a copy of the original XLSX workbook.

    The uploaded source bytes are never changed. Existing result columns with the
    same headers are refreshed on a subsequent run instead of being duplicated.
    """

    HEADERS = [
        "Kết quả đối chiếu",
        "Tên trong PDF",
        "Địa chỉ trong PDF",
        "Địa chỉ Excel sau chuẩn hóa",
        "Địa chỉ PDF sau chuẩn hóa",
        "Đối chiếu địa chỉ",
        "PDF nguồn",
        "Trang PDF",
        "Phương pháp",
        "Góc xoay OCR",
        "Lật ảnh OCR",
        "OCR confidence",
        "Ghi chú đối chiếu",
        "Địa bàn định tuyến",
        "PDF được kiểm tra",
    ]

    STATUS_LABELS = {
        "MATCH": "KHỚP",
        "MISMATCH": "KHÁC DỮ LIỆU",
        "MISSING_IN_PDF": "KHÔNG TÌM THẤY TRONG PDF",
        "MISSING_IN_XLSX": "CHỈ CÓ TRONG PDF",
        "REVIEW": "CẦN KIỂM TRA",
        "OCR_LOW_CONF": "OCR ĐỘ TIN CẬY THẤP",
        "PARSE_ERROR": "LỖI ĐỌC",
        "NO_PDF_ROUTE": "CHƯA XÁC ĐỊNH PDF",
    }

    STATUS_FILLS = {
        "MATCH": "E2F0D9",
        "MISMATCH": "FCE4D6",
        "MISSING_IN_PDF": "F4CCCC",
        "MISSING_IN_XLSX": "F4CCCC",
        "REVIEW": "FFF2CC",
        "OCR_LOW_CONF": "FCE4D6",
        "PARSE_ERROR": "D9E1F2",
        "NO_PDF_ROUTE": "D9E1F2",
    }

    def append_results(
        self,
        source_xlsx: bytes | bytearray,
        *,
        sheet_name: str,
        header_row: int,
        details: list[ReconciliationDetail],
        route_summaries: list[dict[str, Any]] | None = None,
        pdf_summaries: list[dict[str, Any]] | None = None,
    ) -> bytes:
        if not source_xlsx:
            raise ExcelResultWriteError("Workbook XLSX đầu vào rỗng.")
        if header_row < 1:
            raise ValueError("header_row phải bắt đầu từ 1.")

        try:
            workbook = load_workbook(BytesIO(bytes(source_xlsx)))
        except Exception as exc:
            raise ExcelResultWriteError("Không thể mở workbook XLSX để ghi kết quả.") from exc

        if sheet_name not in workbook.sheetnames:
            raise ExcelResultWriteError(f"Không tìm thấy sheet '{sheet_name}' trong workbook.")

        worksheet = workbook[sheet_name]
        if header_row > worksheet.max_row:
            raise ExcelResultWriteError("Dòng tiêu đề nằm ngoài vùng dữ liệu của sheet.")

        result_columns = self._ensure_result_columns(worksheet, header_row)
        details_by_row: dict[int, list[ReconciliationDetail]] = {}
        for detail in details:
            row_number = detail.excel_source.row_number if detail.excel_source else self._row_from_id(detail.row_id)
            if row_number is None:
                continue
            details_by_row.setdefault(int(row_number), []).append(detail)

        for row_number, row_details in details_by_row.items():
            if row_number <= header_row or row_number > worksheet.max_row:
                continue
            values = self._detail_values(row_details)
            for header, value in zip(self.HEADERS, values, strict=True):
                column = result_columns[header]
                cell = worksheet.cell(row=row_number, column=column)
                cell.value = value
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                if header == "Kết quả đối chiếu":
                    aggregate_status = self._aggregate_status(row_details)
                    fill = self.STATUS_FILLS.get(aggregate_status)
                    if fill:
                        cell.fill = PatternFill(fill_type="solid", fgColor=fill)
                    cell.font = Font(bold=True)
                if header == "OCR confidence" and value is not None:
                    cell.number_format = "0.0%"

        last_result_column = max(result_columns.values())
        if worksheet.auto_filter.ref:
            worksheet.auto_filter.ref = self._extend_filter_ref(
                worksheet.auto_filter.ref, last_result_column, worksheet.max_row
            )
        else:
            worksheet.auto_filter.ref = (
                f"A{header_row}:{get_column_letter(last_result_column)}{worksheet.max_row}"
            )

        if route_summaries is not None or pdf_summaries is not None:
            self._write_summary_sheet(
                workbook,
                sheet_name=sheet_name,
                details=details,
                route_summaries=route_summaries or [],
                pdf_summaries=pdf_summaries or [],
            )

        output = BytesIO()
        try:
            workbook.save(output)
        except Exception as exc:
            raise ExcelResultWriteError("Không thể tạo workbook kết quả.") from exc
        finally:
            workbook.close()
        return output.getvalue()

    def _ensure_result_columns(self, worksheet: Any, header_row: int) -> dict[str, int]:
        existing: dict[str, int] = {}
        for column in range(1, worksheet.max_column + 1):
            value = worksheet.cell(row=header_row, column=column).value
            if isinstance(value, str) and value.strip() in self.HEADERS:
                existing[value.strip()] = column

        next_column = worksheet.max_column + 1
        result: dict[str, int] = {}
        for header in self.HEADERS:
            if header in existing:
                result[header] = existing[header]
                continue
            result[header] = next_column
            cell = worksheet.cell(row=header_row, column=next_column)
            cell.value = header
            # Copy the neighboring header style when present; use a readable
            # neutral style only when the source workbook has no styled header.
            if next_column > 1:
                neighbor = worksheet.cell(row=header_row, column=next_column - 1)
                if neighbor.has_style:
                    cell._style = copy(neighbor._style)
            if not cell.has_style:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(fill_type="solid", fgColor="243447")
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            next_column += 1

        widths = [22, 40, 44, 44, 44, 24, 28, 12, 28, 14, 14, 16, 72, 24, 42]
        for header, width in zip(self.HEADERS, widths, strict=True):
            worksheet.column_dimensions[get_column_letter(result[header])].width = width
        worksheet.row_dimensions[header_row].height = max(worksheet.row_dimensions[header_row].height or 15, 30)
        return result

    @staticmethod
    def _aggregate_status(details: list[ReconciliationDetail]) -> str:
        priority = {
            "PARSE_ERROR": 0,
            "NO_PDF_ROUTE": 1,
            "OCR_LOW_CONF": 2,
            "REVIEW": 3,
            "MISMATCH": 4,
            "MISSING_IN_PDF": 5,
            "MATCH": 6,
        }
        return min(details, key=lambda item: priority.get(item.status, 2)).status if details else "REVIEW"

    def _detail_values(self, details: list[ReconciliationDetail]) -> list[Any]:
        name_detail = next((item for item in details if item.field_name == "company_name"), details[0])
        address_detail = next((item for item in details if item.field_name == "address"), None)
        source = name_detail.pdf_source or (address_detail.pdf_source if address_detail else None)
        suggested = [candidate for item in details for candidate in (item.suggested_candidates or [])]
        pdf_names: list[str] = []
        pdf_files: list[str] = []
        pdf_pages: list[str] = []

        if name_detail.pdf_key_raw not in (None, ""):
            if isinstance(name_detail.pdf_key_raw, list):
                pdf_names.extend(str(value) for value in name_detail.pdf_key_raw if value not in (None, ""))
            else:
                pdf_names.append(str(name_detail.pdf_key_raw))
        for candidate in suggested:
            name = candidate.get("pdf_value")
            if name and str(name) not in pdf_names:
                pdf_names.append(str(name))
            file_name = candidate.get("file_name")
            if file_name and str(file_name) not in pdf_files:
                pdf_files.append(str(file_name))
            page_number = candidate.get("page_number")
            if page_number is not None:
                pdf_pages.append(str(page_number))

        if source:
            if source.file_name and source.file_name not in pdf_files:
                pdf_files.insert(0, source.file_name)
            if source.page_number is not None:
                pdf_pages.insert(0, str(source.page_number))

        method_parts = [
            part for item in details
            for part in (item.match_method, item.pdf_source.extraction_method if item.pdf_source else None,
                         item.pdf_source.engine if item.pdf_source else None)
            if part
        ]
        method = ",".join(dict.fromkeys(method_parts))
        note = " | ".join(dict.fromkeys(item.reason for item in details if item.reason))
        if suggested:
            suggestion_text = "; ".join(
                f"{item.get('pdf_value', '')} ({item.get('score', '')} điểm; "
                f"địa chỉ: {item.get('address', '')}; {item.get('file_name', '')}, "
                f"trang {item.get('page_number', '')})"
                for item in suggested
            )
            note = f"{note} | Gợi ý, không tự xác nhận: {suggestion_text}".strip(" |")

        aggregate_status = self._aggregate_status(details)
        address_status = (
            self.STATUS_LABELS.get(address_detail.status, address_detail.status)
            if address_detail else "KHÔNG CÓ DỮ LIỆU ĐỊA CHỈ PDF"
        )
        return [
            self.STATUS_LABELS.get(aggregate_status, aggregate_status),
            "; ".join(pdf_names),
            str(address_detail.pdf_raw_value or "") if address_detail else "",
            str(address_detail.excel_normalized_value or "") if address_detail else "",
            str(address_detail.pdf_normalized_value or "") if address_detail else "",
            address_status,
            "; ".join(pdf_files),
            "; ".join(dict.fromkeys(pdf_pages)),
            method,
            f"{source.rotation_degrees}°" if source and source.rotation_degrees is not None else "",
            (
                ("CÓ" if getattr(source, "flip_horizontal", False) else "KHÔNG")
                if source and source.extraction_method in {"ocr", "ocr_grid"}
                else ""
            ),
            name_detail.confidence,
            note,
            name_detail.route_region or next(
                (item.route_region for item in details if item.route_region), ""
            ),
            "; ".join(
                dict.fromkeys(
                    pdf_name
                    for item in details
                    for pdf_name in (item.routed_pdf_files or [])
                )
            ),
        ]


    def _write_summary_sheet(
        self,
        workbook: Any,
        *,
        sheet_name: str,
        details: list[ReconciliationDetail],
        route_summaries: list[dict[str, Any]],
        pdf_summaries: list[dict[str, Any]],
    ) -> None:
        marker = "XLSX_PDF_RECONCILER_SUMMARY_V1"
        summary = next(
            (ws for ws in workbook.worksheets if ws.cell(1, 1).value == marker),
            None,
        )
        if summary is None:
            base_name = "Tổng hợp đối chiếu"
            name = base_name
            suffix = 2
            while name in workbook.sheetnames:
                name = f"{base_name} ({suffix})"
                suffix += 1
            summary = workbook.create_sheet(name)
        else:
            summary.delete_rows(1, summary.max_row)

        row_groups: dict[str, list[ReconciliationDetail]] = {}
        for detail in details:
            row_groups.setdefault(detail.row_id, []).append(detail)
        status_counts: dict[str, int] = {}
        for row_details in row_groups.values():
            status = self._aggregate_status(row_details)
            status_counts[status] = status_counts.get(status, 0) + 1

        summary.sheet_view.showGridLines = False
        summary["A1"] = marker
        summary.row_dimensions[1].hidden = True
        summary["A2"] = "TỔNG HỢP ĐỐI CHIẾU XLSX - PDF"
        summary["A2"].font = Font(bold=True, size=16, color="FFFFFF")
        summary["A2"].fill = PatternFill("solid", fgColor="243447")
        summary.merge_cells("A2:D2")
        summary["A3"] = "Sheet Excel được đối chiếu"
        summary["B3"] = sheet_name
        summary["A4"] = "Thời điểm tạo"
        summary["B4"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        summary["A5"] = "Tổng dòng Excel có kết quả"
        summary["B5"] = len(row_groups)

        summary["A7"] = "KẾT QUẢ THEO TRẠNG THÁI"
        summary["A7"].font = Font(bold=True, color="FFFFFF")
        summary["A7"].fill = PatternFill("solid", fgColor="365F91")
        summary["A8"] = "Trạng thái"
        summary["B8"] = "Số dòng"
        status_order = [
            "MATCH", "MISMATCH", "MISSING_IN_PDF", "REVIEW",
            "OCR_LOW_CONF", "NO_PDF_ROUTE", "PARSE_ERROR",
        ]
        for col in (1, 2):
            summary.cell(8, col).font = Font(bold=True)
            summary.cell(8, col).fill = PatternFill("solid", fgColor="D9EAF7")
        current_row = 9
        for status in status_order:
            summary.cell(current_row, 1, self.STATUS_LABELS.get(status, status))
            summary.cell(current_row, 2, status_counts.get(status, 0))
            current_row += 1

        current_row += 1
        summary.cell(current_row, 1, "ĐỊA BÀN → PDF ĐƯỢC KIỂM TRA")
        summary.cell(current_row, 1).font = Font(bold=True, color="FFFFFF")
        summary.cell(current_row, 1).fill = PatternFill("solid", fgColor="365F91")
        current_row += 1
        route_headers = [
            "Địa bàn sau chuẩn hóa", "Địa danh cũ nhận diện", "Số dòng Excel",
            "Địa chỉ mẫu", "PDF tự động chọn", "Trạng thái định tuyến", "Ghi chú chuẩn hóa",
        ]
        for col, value in enumerate(route_headers, start=1):
            cell = summary.cell(current_row, col, value)
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="D9EAF7")
        current_row += 1
        for item in route_summaries:
            values = [
                item.get("Địa bàn sau chuẩn hóa", ""),
                item.get("Địa danh cũ nhận diện", ""),
                item.get("Số dòng Excel", 0),
                item.get("Địa chỉ mẫu", ""),
                item.get("PDF tự động chọn", ""),
                item.get("Trạng thái định tuyến", ""),
                item.get("Ghi chú chuẩn hóa", ""),
            ]
            for col, value in enumerate(values, start=1):
                summary.cell(current_row, col, value)
            current_row += 1

        current_row += 1
        summary.cell(current_row, 1, "TÌNH TRẠNG XỬ LÝ PDF")
        summary.cell(current_row, 1).font = Font(bold=True, color="FFFFFF")
        summary.cell(current_row, 1).fill = PatternFill("solid", fgColor="365F91")
        current_row += 1
        pdf_headers = ["PDF", "Số trang", "Trang OCR", "Trang lỗi OCR", "Bảng nhận diện", "Dòng cơ sở trích xuất"]
        for col, value in enumerate(pdf_headers, start=1):
            cell = summary.cell(current_row, col, value)
            cell.font = Font(bold=True)
            cell.fill = PatternFill("solid", fgColor="D9EAF7")
        current_row += 1
        for item in pdf_summaries:
            values = [
                item.get("PDF", ""), item.get("Số trang", ""),
                item.get("Trang OCR", 0), item.get("Trang lỗi OCR", 0),
                item.get("Bảng nhận diện", 0), item.get("Dòng cơ sở trích xuất", 0),
            ]
            for col, value in enumerate(values, start=1):
                summary.cell(current_row, col, value)
            current_row += 1

        widths = {"A": 30, "B": 30, "C": 16, "D": 58, "E": 38, "F": 24, "G": 72}
        for column, width in widths.items():
            summary.column_dimensions[column].width = width
        summary.freeze_panes = "A8"

    @staticmethod
    def _row_from_id(row_id: str) -> int | None:
        try:
            return int(str(row_id).rsplit(":", 1)[1])
        except (IndexError, TypeError, ValueError):
            return None

    @staticmethod
    def _extend_filter_ref(reference: str, last_column: int, last_row: int) -> str:
        from openpyxl.utils.cell import range_boundaries

        try:
            min_col, min_row, max_col, max_row = range_boundaries(reference)
        except ValueError:
            return f"A1:{get_column_letter(last_column)}{last_row}"
        max_col = max(max_col, last_column)
        max_row = max(max_row, last_row)
        return f"{get_column_letter(min_col)}{min_row}:{get_column_letter(max_col)}{max_row}"
