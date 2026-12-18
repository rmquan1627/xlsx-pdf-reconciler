from io import BytesIO

from openpyxl import load_workbook

from src.extractor import Extractor
from src.matcher import Matcher
from src.models import ExcelRow, ExcelSheetData, PDFTable, SourceReference
from src.report_generator import ReportGenerator


def test_native_table_to_matcher_to_xlsx_report_end_to_end():
    excel_rows = [
        ExcelRow(
            row_number=2,
            values={"Tên khách hàng": "Công ty Alpha"},
            sources={
                "Tên khách hàng": SourceReference(
                    "xlsx", "customers.xlsx", "Khách hàng", 2, "Tên khách hàng"
                )
            },
        ),
        ExcelRow(
            row_number=3,
            values={"Tên khách hàng": "Công ty Beta"},
            sources={
                "Tên khách hàng": SourceReference(
                    "xlsx", "customers.xlsx", "Khách hàng", 3, "Tên khách hàng"
                )
            },
        ),
        ExcelRow(
            row_number=4,
            values={"Tên khách hàng": "Công ty Không Có"},
            sources={
                "Tên khách hàng": SourceReference(
                    "xlsx", "customers.xlsx", "Khách hàng", 4, "Tên khách hàng"
                )
            },
        ),
    ]
    excel_data = ExcelSheetData(
        file_name="customers.xlsx",
        sheet_name="Khách hàng",
        header_row=1,
        columns=["Tên khách hàng"],
        rows=excel_rows,
    )
    tables = [
        PDFTable(
            file_name="native.pdf",
            page_number=3,
            table_index=0,
            rows=[
                ["STT", "Tên cơ sở", "Địa chỉ"],
                ["1", "Công ty Alpha", "Đường A"],
            ],
            extraction_method="pdfplumber",
        ),
        PDFTable(
            file_name="native.pdf",
            page_number=4,
            table_index=0,
            rows=[["2", "Công ty Beta", "Đường B"]],
            extraction_method="pdfplumber",
        ),
    ]

    extraction = Extractor().extract_document_tables(tables)
    details = Matcher().reconcile(
        excel_data,
        extraction.records,
        excel_key_column="Tên khách hàng",
        fuzzy_suggestions=False,
    )
    report_bytes = ReportGenerator().generate(
        details,
        excel_file_name="customers.xlsx",
        pdf_file_names=["native.pdf"],
        sheet_name="Khách hàng",
    )
    workbook = load_workbook(BytesIO(report_bytes), data_only=True)

    assert extraction.recognized_table_count == 2
    assert [record.sources["company_name"].page_number for record in extraction.records] == [3, 4]
    assert [item.status for item in details] == ["MATCH", "MATCH", "MISSING_IN_PDF"]
    assert workbook.sheetnames == ["Summary", "Details", "Unmatched"]
    assert workbook["Details"].max_row == 4
    assert workbook["Details"]["I2"].value == "MATCH"
    assert '"page_number": 4' in workbook["Details"]["L3"].value
    assert workbook["Unmatched"].max_row == 2


def test_excel_pdf_match_is_written_back_into_original_workbook_copy():
    from openpyxl import Workbook, load_workbook

    from src.excel_reader import ExcelReader
    from src.excel_result_writer import ExcelResultWriter

    source_wb = Workbook()
    source_ws = source_wb.active
    source_ws.title = "Khách hàng"
    source_ws.append(["Tên khách hàng", "Ghi chú"])
    source_ws.append(["Công ty Alpha", "Original value"])
    source_ws.append(["Công ty Missing", "Must remain"])
    buffer = BytesIO()
    source_wb.save(buffer)
    source_wb.close()
    original_bytes = buffer.getvalue()

    excel_data = ExcelReader().read_sheet(
        original_bytes,
        file_name="customers.xlsx",
        sheet_name="Khách hàng",
        header_row=1,
    )
    table = PDFTable(
        file_name="province.pdf",
        page_number=2,
        table_index=0,
        rows=[
            ["STT", "Tên cơ sở", "Địa chỉ"],
            ["1", "Công ty Alpha", "Đường A"],
        ],
        extraction_method="pdfplumber",
    )
    records = Extractor().extract_document_tables([table]).records
    details = Matcher().reconcile(
        excel_data,
        records,
        excel_key_column="Tên khách hàng",
        fuzzy_suggestions=False,
    )
    result_bytes = ExcelResultWriter().append_results(
        original_bytes,
        sheet_name="Khách hàng",
        header_row=1,
        details=details,
    )

    original = load_workbook(BytesIO(original_bytes), data_only=True)
    result = load_workbook(BytesIO(result_bytes), data_only=True)
    try:
        source = original["Khách hàng"]
        output = result["Khách hàng"]
        headers = {output.cell(1, column).value: column for column in range(1, output.max_column + 1)}
        assert source.max_column == 2
        assert output.cell(2, headers["Kết quả đối chiếu"]).value == "KHỚP"
        assert output.cell(2, headers["PDF nguồn"]).value == "province.pdf"
        assert output.cell(2, headers["Trang PDF"]).value == "2"
        assert output.cell(2, headers["Góc xoay OCR"]).value is None
        assert output.cell(3, headers["Kết quả đối chiếu"]).value == "KHÔNG TÌM THẤY TRONG PDF"
        assert output["B2"].value == "Original value"
    finally:
        original.close()
        result.close()
