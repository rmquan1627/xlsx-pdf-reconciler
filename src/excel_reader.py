from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd

from .models import ExcelRow, ExcelSheetData, SourceReference


class ExcelReadError(RuntimeError):
    pass


class ExcelReader:
    """Reads XLSX without modifying the workbook or its source file."""

    @staticmethod
    def _source(source: str | Path | bytes | bytearray | BytesIO) -> Any:
        if isinstance(source, (bytes, bytearray)):
            return BytesIO(source)
        if isinstance(source, BytesIO):
            source.seek(0)
            return source
        return source

    def list_sheets(self, source: str | Path | bytes | bytearray | BytesIO) -> list[str]:
        try:
            with pd.ExcelFile(self._source(source), engine="openpyxl") as excel:
                return list(excel.sheet_names)
        except Exception as exc:
            raise ExcelReadError("Không thể mở workbook XLSX hoặc file không hợp lệ.") from exc

    def read_sheet(
        self,
        source: str | Path | bytes | bytearray | BytesIO,
        *,
        file_name: str,
        sheet_name: str,
        header_row: int = 1,
    ) -> ExcelSheetData:
        if header_row < 1:
            raise ValueError("header_row must be a 1-based row number")
        try:
            frame = pd.read_excel(
                self._source(source),
                sheet_name=sheet_name,
                header=header_row - 1,
                dtype=object,
                keep_default_na=False,
                engine="openpyxl",
            )
        except Exception as exc:
            raise ExcelReadError(f"Không thể đọc sheet '{sheet_name}'.") from exc

        columns = [str(c).strip() for c in frame.columns]
        frame.columns = columns
        rows: list[ExcelRow] = []
        for index, record in frame.iterrows():
            excel_row_number = header_row + int(index) + 1
            values = {column: record[column] for column in columns}
            sources = {
                column: SourceReference(
                    source_type="xlsx",
                    file_name=file_name,
                    sheet_name=sheet_name,
                    row_number=excel_row_number,
                    column_name=column,
                    extraction_method="openpyxl/pandas",
                )
                for column in columns
            }
            rows.append(ExcelRow(row_number=excel_row_number, values=values, sources=sources))

        return ExcelSheetData(
            file_name=file_name,
            sheet_name=sheet_name,
            header_row=header_row,
            columns=columns,
            rows=rows,
        )
