from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from io import BytesIO
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from .models import ReconciliationDetail


class ReportGenerator:
    DETAIL_HEADERS = [
        "Row ID", "Excel key (raw)", "PDF key (raw)", "Field", "Excel raw value",
        "PDF raw value", "Excel normalized", "PDF normalized", "Status", "Reason",
        "Excel source", "PDF source", "Match method", "Confidence", "Suggested candidates",
    ]

    def generate(
        self,
        details: list[ReconciliationDetail],
        *,
        excel_file_name: str,
        pdf_file_names: list[str],
        sheet_name: str,
    ) -> bytes:
        wb = Workbook()
        summary = wb.active
        summary.title = "Summary"
        summary.append(["XLSX-PDF Reconciler - Summary"])
        summary["A1"].font = Font(size=16, bold=True, color="FFFFFF")
        summary["A1"].fill = PatternFill("solid", fgColor="243447")
        summary.append(["Run timestamp", datetime.now().astimezone().isoformat(timespec="seconds")])
        summary.append(["Excel file", excel_file_name])
        summary.append(["Excel sheet", sheet_name])
        summary.append(["PDF files", "; ".join(pdf_file_names)])
        summary.append(["Detail rows", len(details)])
        summary.append([])
        summary.append(["Status", "Count"])
        counts = Counter(item.status for item in details)
        for status in sorted(counts):
            summary.append([status, counts[status]])
        summary.freeze_panes = "A8"
        summary.column_dimensions["A"].width = 28
        summary.column_dimensions["B"].width = 80

        details_ws = wb.create_sheet("Details")
        details_ws.append(self.DETAIL_HEADERS)
        for item in details:
            details_ws.append([
                item.row_id,
                self._cell_value(item.excel_key_raw),
                self._cell_value(item.pdf_key_raw),
                item.field_name,
                self._cell_value(item.excel_raw_value),
                self._cell_value(item.pdf_raw_value),
                self._cell_value(item.excel_normalized_value),
                self._cell_value(item.pdf_normalized_value),
                item.status,
                item.reason,
                json.dumps(item.excel_source.to_dict(), ensure_ascii=False) if item.excel_source else "",
                json.dumps(item.pdf_source.to_dict(), ensure_ascii=False) if item.pdf_source else "",
                item.match_method or "",
                item.confidence,
                json.dumps(item.suggested_candidates, ensure_ascii=False),
            ])
        details_ws.freeze_panes = "A2"
        details_ws.auto_filter.ref = details_ws.dimensions
        widths = [24, 34, 48, 20, 34, 48, 28, 28, 20, 56, 54, 54, 28, 14, 55]
        for idx, width in enumerate(widths, start=1):
            details_ws.column_dimensions[get_column_letter(idx)].width = width
        for cell in details_ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="243447")
            cell.alignment = Alignment(wrap_text=True, vertical="center")
        details_ws.row_dimensions[1].height = 32
        for row in details_ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)

        unmatched = wb.create_sheet("Unmatched")
        unmatched.append(["Row ID", "Excel key", "PDF key", "Status", "Reason", "Suggested candidates"])
        for item in details:
            if item.status in {"MISSING_IN_PDF", "MISSING_IN_XLSX", "REVIEW", "OCR_LOW_CONF", "PARSE_ERROR"}:
                unmatched.append([
                    item.row_id,
                    self._cell_value(item.excel_key_raw),
                    self._cell_value(item.pdf_key_raw),
                    item.status,
                    item.reason,
                    json.dumps(item.suggested_candidates, ensure_ascii=False),
                ])
        unmatched.freeze_panes = "A2"
        unmatched.auto_filter.ref = unmatched.dimensions
        for idx, width in enumerate([30, 40, 55, 20, 60, 60], start=1):
            unmatched.column_dimensions[get_column_letter(idx)].width = width
        for sheet in (summary, details_ws, unmatched):
            sheet.sheet_view.showGridLines = False

        output = BytesIO()
        wb.save(output)
        return output.getvalue()

    @staticmethod
    def _cell_value(value: Any) -> Any:
        if value is None:
            return ""
        if isinstance(value, (dict, list, tuple)):
            return json.dumps(value, ensure_ascii=False, default=str)
        return str(value)
