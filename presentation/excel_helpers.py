from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import pandas as pd

from src.excel_result_writer import ExcelResultWriter
from src.normalizer import normalize_text


def preferred_sheet(sheets: list[str]) -> str:
    for candidate in ("Khách hàng", "Khach hang", "Sheet1"):
        if candidate in sheets:
            return candidate
    return sheets[0]


def find_column(columns: list[str], aliases: tuple[str, ...]) -> str | None:
    normalized = {column: normalize_text(column, alphanumeric_only=False) for column in columns}
    normalized_aliases = [normalize_text(alias, alphanumeric_only=False) for alias in aliases]
    for alias in normalized_aliases:
        for column, value in normalized.items():
            if value == alias:
                return column
    for column, value in normalized.items():
        if any(alias and alias in value for alias in normalized_aliases):
            return column
    return None


def safe_output_name(file_name: str) -> str:
    stem = Path(file_name).stem
    safe_stem = re.sub(r"[^\w.-]+", "_", stem, flags=re.UNICODE).strip("_.") or "ket_qua"
    return f"{safe_stem}_da_doi_chieu.xlsx"


def row_status(details: list[Any]) -> str:
    return ExcelResultWriter._aggregate_status(details)


def result_preview(details: list[Any]) -> pd.DataFrame:
    grouped: dict[str, list[Any]] = defaultdict(list)
    for detail in details:
        grouped[detail.row_id].append(detail)
    rows: list[dict[str, Any]] = []
    for row_id, row_details in grouped.items():
        name_detail = next((item for item in row_details if item.field_name == "company_name"), row_details[0])
        address_detail = next((item for item in row_details if item.field_name == "address"), None)
        source = name_detail.pdf_source or (address_detail.pdf_source if address_detail else None)
        pdf_name = name_detail.pdf_key_raw
        if isinstance(pdf_name, list):
            pdf_name = "; ".join(str(value) for value in pdf_name)
        status = row_status(row_details)
        rows.append({
            "Dòng Excel": name_detail.excel_source.row_number if name_detail.excel_source else row_id,
            "Tên công ty": name_detail.excel_key_raw,
            "Địa chỉ Excel": name_detail.excel_raw_value,
            "Địa bàn định tuyến": name_detail.route_region or "",
            "PDF được kiểm tra": "; ".join(name_detail.routed_pdf_files or []),
            "Tên trong PDF": pdf_name or "",
            "Địa chỉ trong PDF": address_detail.pdf_raw_value if address_detail else "",
            "Kết quả": ExcelResultWriter.STATUS_LABELS.get(status, status),
            "PDF nguồn": source.file_name if source else "",
            "Trang": source.page_number if source else "",
            "Ghi chú": " | ".join(dict.fromkeys(item.reason for item in row_details if item.reason)),
        })
    return pd.DataFrame(rows)
