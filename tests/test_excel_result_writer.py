from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

from src.excel_result_writer import ExcelResultWriter
from src.models import ReconciliationDetail, SourceReference


def _workbook_bytes() -> bytes:
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Khách hàng"
    ws.append(["Tên khách hàng", "Địa chỉ", "Ghi chú"])
    ws.append(["Công ty A", "Hà Nội", "Giữ nguyên"])
    ws.append(["Công ty B", "TP.HCM", "Dòng hai"])
    ws["A1"].font = Font(bold=True, color="FF0000")
    other = workbook.create_sheet("Khác")
    other["A1"] = "Không thay đổi"
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _detail(row: int, status: str, pdf_name: str | None, page: int | None) -> ReconciliationDetail:
    return ReconciliationDetail(
        row_id=f"Khách hàng:{row}",
        excel_key_raw="Công ty A" if row == 2 else "Công ty B",
        pdf_key_raw=pdf_name,
        field_name="company_name",
        excel_raw_value="Công ty A" if row == 2 else "Công ty B",
        pdf_raw_value=pdf_name,
        excel_normalized_value="cong ty a" if row == 2 else "cong ty b",
        pdf_normalized_value="cong ty a" if pdf_name else None,
        status=status,
        reason="Kết quả kiểm thử",
        excel_source=SourceReference(
            source_type="xlsx", file_name="input.xlsx", sheet_name="Khách hàng",
            row_number=row, column_name="Tên khách hàng"
        ),
        pdf_source=(
            SourceReference(
                source_type="pdf", file_name="TinhA.pdf", page_number=page,
                extraction_method="ocr_grid", engine="tesseract", confidence=0.91,
                rotation_degrees=90
            ) if pdf_name else None
        ),
        match_method="exact_normalized_key",
        confidence=0.91 if pdf_name else None,
    )


def test_appends_results_to_copy_and_preserves_other_sheets_and_values() -> None:
    original = _workbook_bytes()
    output = ExcelResultWriter().append_results(
        original,
        sheet_name="Khách hàng",
        header_row=1,
        details=[_detail(2, "MATCH", "Công ty A", 3), _detail(3, "MISSING_IN_PDF", None, None)],
    )

    source_wb = load_workbook(BytesIO(original))
    result_wb = load_workbook(BytesIO(output))
    try:
        source_ws = source_wb["Khách hàng"]
        result_ws = result_wb["Khách hàng"]
        assert source_ws.max_column == 3
        assert result_ws.max_column == 18
        headers = {result_ws.cell(1, col).value: col for col in range(1, result_ws.max_column + 1)}
        assert result_ws.cell(2, headers["Kết quả đối chiếu"]).value == "KHỚP"
        assert result_ws.cell(2, headers["PDF nguồn"]).value == "TinhA.pdf"
        assert result_ws.cell(2, headers["Trang PDF"]).value == "3"
        assert result_ws.cell(2, headers["Góc xoay OCR"]).value == "90°"
        assert result_ws.cell(2, headers["Lật ảnh OCR"]).value == "KHÔNG"
        assert result_ws.cell(3, headers["Kết quả đối chiếu"]).value == "KHÔNG TÌM THẤY TRONG PDF"
        assert result_ws["C2"].value == "Giữ nguyên"
        assert result_wb["Khác"]["A1"].value == "Không thay đổi"
        assert result_ws["A1"].font.bold is True
    finally:
        source_wb.close()
        result_wb.close()


def test_writer_combines_name_and_address_fields_into_one_excel_row():
    from src.models import ReconciliationDetail

    name = _detail(2, "MATCH", "Công ty A", 3)
    address = ReconciliationDetail(
        row_id="Khách hàng:2",
        excel_key_raw="Công ty A",
        pdf_key_raw="Công ty A",
        field_name="address",
        excel_raw_value="Số 1 đường A",
        pdf_raw_value="Số 9 đường A",
        excel_normalized_value="SO1DUONGA",
        pdf_normalized_value="SO9DUONGA",
        status="MISMATCH",
        reason="Địa chỉ khác sau chuẩn hóa.",
        excel_source=SourceReference("xlsx", "input.xlsx", "Khách hàng", 2, "Địa chỉ"),
        pdf_source=name.pdf_source,
        match_method="exact_normalized_key",
        confidence=0.91,
    )
    output = ExcelResultWriter().append_results(
        _workbook_bytes(), sheet_name="Khách hàng", header_row=1, details=[name, address]
    )
    workbook = load_workbook(BytesIO(output), data_only=True)
    try:
        ws = workbook["Khách hàng"]
        headers = {ws.cell(1, col).value: col for col in range(1, ws.max_column + 1)}
        assert ws.cell(2, headers["Kết quả đối chiếu"]).value == "KHÁC DỮ LIỆU"
        assert ws.cell(2, headers["Địa chỉ trong PDF"]).value == "Số 9 đường A"
        assert ws.cell(2, headers["Đối chiếu địa chỉ"]).value == "KHÁC DỮ LIỆU"
        assert "Địa chỉ khác" in ws.cell(2, headers["Ghi chú đối chiếu"]).value
    finally:
        workbook.close()


def test_second_run_refreshes_existing_result_columns_instead_of_duplicating() -> None:
    first = ExcelResultWriter().append_results(
        _workbook_bytes(), sheet_name="Khách hàng", header_row=1,
        details=[_detail(2, "MATCH", "Công ty A", 3)],
    )
    second = ExcelResultWriter().append_results(
        first, sheet_name="Khách hàng", header_row=1,
        details=[_detail(2, "REVIEW", "Tên gần giống", 4)],
    )
    workbook = load_workbook(BytesIO(second))
    try:
        ws = workbook["Khách hàng"]
        headers = [ws.cell(1, col).value for col in range(1, ws.max_column + 1)]
        assert headers.count("Kết quả đối chiếu") == 1
        result_col = headers.index("Kết quả đối chiếu") + 1
        pdf_name_col = headers.index("Tên trong PDF") + 1
        assert ws.cell(2, result_col).value == "CẦN KIỂM TRA"
        assert ws.cell(2, pdf_name_col).value == "Tên gần giống"
    finally:
        workbook.close()


def test_flip_column_is_blank_for_native_pdf_records() -> None:
    from io import BytesIO
    from openpyxl import load_workbook

    detail = _detail(2, "MATCH", "Công ty A", 3)
    detail.pdf_source = SourceReference(
        source_type="pdf", file_name="native.pdf", page_number=3,
        extraction_method="pdfplumber",
    )
    output = ExcelResultWriter().append_results(
        _workbook_bytes(), sheet_name="Khách hàng", header_row=1, details=[detail]
    )
    workbook = load_workbook(BytesIO(output), data_only=True)
    try:
        ws = workbook["Khách hàng"]
        headers = [ws.cell(1, col).value for col in range(1, ws.max_column + 1)]
        flip_col = headers.index("Lật ảnh OCR") + 1
        assert ws.cell(2, flip_col).value in (None, "")
    finally:
        workbook.close()
