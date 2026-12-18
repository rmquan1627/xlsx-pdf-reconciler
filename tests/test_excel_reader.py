from io import BytesIO

from openpyxl import Workbook

from src.excel_reader import ExcelReader


def make_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Khách hàng"
    ws.append(["Tên khách hàng", "Địa chỉ"])
    ws.append(["Công ty Ánh Dương", "Quận 1"])
    ws.append([None, "Liên hệ tiếp theo"])
    buffer = BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def test_excel_reader_preserves_blank_key_rows_and_source_reference():
    reader = ExcelReader()
    data = reader.read_sheet(
        make_xlsx(), file_name="sample.xlsx", sheet_name="Khách hàng", header_row=1
    )
    assert data.columns == ["Tên khách hàng", "Địa chỉ"]
    assert len(data.rows) == 2
    assert data.rows[0].values["Tên khách hàng"] == "Công ty Ánh Dương"
    assert data.rows[0].sources["Tên khách hàng"].row_number == 2
    assert data.rows[1].values["Tên khách hàng"] == ""
    assert data.rows[1].sources["Địa chỉ"].row_number == 3


def test_list_sheets():
    assert ExcelReader().list_sheets(make_xlsx()) == ["Khách hàng"]
