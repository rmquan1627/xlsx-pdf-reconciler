from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook, load_workbook

from src.excel_reader import ExcelReader
from src.models import PDFDocumentData, PDFPage, PDFTable
from src.routed_pipeline import run_routed_reconciliation


class FakePDFReader:
    def __init__(self, records_by_file):
        self.records_by_file = records_by_file
        self.called_files = []

    def read_pdf(self, source, *, file_name, **kwargs):
        self.called_files.append(file_name)
        table_rows = self.records_by_file[file_name]
        table = PDFTable(
            file_name=file_name,
            page_number=1,
            table_index=0,
            rows=table_rows,
            extraction_method="pdfplumber",
        )
        page = PDFPage(
            file_name=file_name,
            page_number=1,
            text="Danh sách cơ sở sử dụng năng lượng trọng điểm",
            extraction_method="native_text",
            native_text_chars=55,
        )
        return PDFDocumentData(file_name=file_name, page_count=1, pages=[page], tables=[table])


def _xlsx_bytes(name="Công ty ABS", address="Đường 3/2, TP.HCM"):
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Khách hàng"
    ws.append(["Tên khách hàng", "Địa chỉ"])
    ws.append([name, address])
    buffer = BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _excel_data(data: bytes):
    return ExcelReader().read_sheet(
        data, file_name="customers.xlsx", sheet_name="Khách hàng", header_row=1
    )


def test_pipeline_reads_only_pdf_routed_from_excel_address_and_checks_address():
    source = _xlsx_bytes()
    data = _excel_data(source)
    pdf_reader = FakePDFReader(
        {
            "TPHCM.pdf": [
                ["STT", "Tên cơ sở", "Địa chỉ"],
                ["1", "Công ty ABS", "Đường 3/2, TP.HCM"],
            ],
            "TâyNinh.pdf": [
                ["STT", "Tên cơ sở", "Địa chỉ"],
                ["1", "Công ty ABS", "KCN Phước Đông, Tây Ninh"],
            ],
        }
    )
    result = run_routed_reconciliation(
        source_xlsx=source,
        excel_data=data,
        key_column="Tên khách hàng",
        address_column="Địa chỉ",
        pdf_bytes_by_name={"TPHCM.pdf": b"hcm", "TâyNinh.pdf": b"tn"},
        route_mapping={"REGION:TP.HCM": ["TPHCM.pdf"]},
        pdf_reader=pdf_reader,
        auto_detect_orientation=False,
    )

    assert pdf_reader.called_files == ["TPHCM.pdf"]
    assert {detail.field_name for detail in result.details} == {"company_name", "address"}
    assert all(detail.status == "MATCH" for detail in result.details)
    assert all(detail.routed_pdf_files == ["TPHCM.pdf"] for detail in result.details)
    workbook = load_workbook(BytesIO(result.output_bytes), data_only=True)
    try:
        ws = workbook["Khách hàng"]
        headers = {ws.cell(1, col).value: col for col in range(1, ws.max_column + 1)}
        assert ws.cell(2, headers["Kết quả đối chiếu"]).value == "KHỚP"
        assert ws.cell(2, headers["Địa chỉ trong PDF"]).value == "Đường 3/2, TP.HCM"
        assert ws.cell(2, headers["Địa bàn định tuyến"]).value == "Thành phố Hồ Chí Minh"
        assert ws.cell(2, headers["PDF được kiểm tra"]).value == "TPHCM.pdf"
        assert "Tổng hợp đối chiếu" in workbook.sheetnames
        summary = workbook["Tổng hợp đối chiếu"]
        assert summary["A2"].value == "TỔNG HỢP ĐỐI CHIẾU XLSX - PDF"
        assert summary["A5"].value == "Tổng dòng Excel có kết quả"
        assert summary["B5"].value == 1
    finally:
        workbook.close()


def test_pipeline_marks_exact_name_with_wrong_address_as_mismatch():
    source = _xlsx_bytes()
    data = _excel_data(source)
    pdf_reader = FakePDFReader(
        {
            "TPHCM.pdf": [
                ["STT", "Tên cơ sở", "Địa chỉ"],
                ["1", "Công ty ABS", "Đường A, TP.HCM"],
            ]
        }
    )
    result = run_routed_reconciliation(
        source_xlsx=source,
        excel_data=data,
        key_column="Tên khách hàng",
        address_column="Địa chỉ",
        pdf_bytes_by_name={"TPHCM.pdf": b"hcm"},
        route_mapping={"REGION:TP.HCM": ["TPHCM.pdf"]},
        pdf_reader=pdf_reader,
        auto_detect_orientation=False,
    )
    address_detail = next(item for item in result.details if item.field_name == "address")
    assert address_detail.status == "MISMATCH"
    assert "địa chỉ khác" in address_detail.reason.lower()


def test_pipeline_does_not_claim_missing_when_no_pdf_route_exists():
    source = _xlsx_bytes(address="Hội An")
    data = _excel_data(source)
    pdf_reader = FakePDFReader({})
    result = run_routed_reconciliation(
        source_xlsx=source,
        excel_data=data,
        key_column="Tên khách hàng",
        address_column="Địa chỉ",
        pdf_bytes_by_name={"TPHCM.pdf": b"hcm"},
        route_mapping={},
        pdf_reader=pdf_reader,
    )
    assert pdf_reader.called_files == []
    assert len(result.details) == 1
    assert result.details[0].status == "NO_PDF_ROUTE"


def test_scan_pdf_uses_sample_name_and_address_columns():
    source = _xlsx_bytes(name="Công ty ABS", address="Đường 3/2, Tỉnh Tây Ninh")
    data = _excel_data(source)

    class FakeScanReader:
        def read_pdf(self, source, *, file_name, **kwargs):
            table = PDFTable(
                file_name=file_name, page_number=4, table_index=0,
                rows=[["1", "Công ty ABS", "Đường 3/2, Tỉnh Tây Ninh", "Lĩnh vực", "Ngành", "TOE"]],
                extraction_method="ocr_grid", engine="tesseract",
                cell_confidences=[[0.95, 0.95, 0.95, 0.95, 0.95, 0.95]],
            )
            page = PDFPage(
                file_name=file_name, page_number=4, text="Công ty ABS Đường 3/2 Tỉnh Tây Ninh",
                extraction_method="ocr", native_text_chars=0, ocr_engine="tesseract",
                ocr_confidence=0.95, ocr_rotation_degrees=270,
            )
            return PDFDocumentData(file_name=file_name, page_count=26, pages=[page], tables=[table])

    result = run_routed_reconciliation(
        source_xlsx=source, excel_data=data, key_column="Tên khách hàng", address_column="Địa chỉ",
        pdf_bytes_by_name={"TâyNinh.pdf": b"scan"},
        route_mapping={"REGION:TÂY NINH": ["TâyNinh.pdf"]},
        pdf_reader=FakeScanReader(), auto_detect_orientation=True,
    )
    assert len(result.details) == 2
    assert all(detail.status == "MATCH" for detail in result.details)
    address_detail = next(detail for detail in result.details if detail.field_name == "address")
    assert address_detail.pdf_raw_value == "Đường 3/2, Tỉnh Tây Ninh"
    workbook = load_workbook(BytesIO(result.output_bytes), data_only=True)
    try:
        ws = workbook["Khách hàng"]
        headers = {ws.cell(1, col).value: col for col in range(1, ws.max_column + 1)}
        assert ws.cell(2, headers["Địa chỉ trong PDF"]).value == "Đường 3/2, Tỉnh Tây Ninh"
        assert "Tổng hợp đối chiếu" in workbook.sheetnames
    finally:
        workbook.close()


def test_pipeline_keeps_old_and_current_province_rows_in_their_own_pdf():
    workbook = Workbook()
    ws = workbook.active
    ws.title = "Khách hàng"
    ws.append(["Tên khách hàng", "Địa chỉ"])
    ws.append(["Công ty Bình Dương", "KCN Sóng Thần, Bình Dương"])
    ws.append(["Công ty HCM", "Đường 3/2, TP.HCM"])
    buffer = BytesIO()
    workbook.save(buffer)
    source = buffer.getvalue()
    workbook.close()
    data = _excel_data(source)

    from src.routing import build_address_route_groups
    from src.admin_address import AdminAddressResolver

    resolver = AdminAddressResolver()
    files = ["TPHCM.pdf", "BinhDuong.pdf"]
    groups = build_address_route_groups(
        data.rows, address_column="Địa chỉ", pdf_file_names=files, resolver=resolver
    )
    route_mapping = {group.route_key: group.suggested_pdf_names for group in groups}
    pdf_reader = FakePDFReader(
        {
            "BinhDuong.pdf": [
                ["STT", "Tên cơ sở", "Địa chỉ"],
                ["1", "Công ty Bình Dương", "KCN Sóng Thần, Bình Dương"],
            ],
            "TPHCM.pdf": [
                ["STT", "Tên cơ sở", "Địa chỉ"],
                ["1", "Công ty HCM", "Đường 3/2, TP.HCM"],
            ],
        }
    )
    result = run_routed_reconciliation(
        source_xlsx=source,
        excel_data=data,
        key_column="Tên khách hàng",
        address_column="Địa chỉ",
        pdf_bytes_by_name={"TPHCM.pdf": b"hcm", "BinhDuong.pdf": b"old-hcm"},
        route_mapping=route_mapping,
        pdf_reader=pdf_reader,
        auto_detect_orientation=False,
        address_resolver=resolver,
    )

    assert set(pdf_reader.called_files) == {"TPHCM.pdf", "BinhDuong.pdf"}
    detail_by_row = {}
    for detail in result.details:
        detail_by_row.setdefault(detail.row_id, detail)
    assert detail_by_row["Khách hàng:2"].routed_pdf_files == ["BinhDuong.pdf"]
    assert detail_by_row["Khách hàng:3"].routed_pdf_files == ["TPHCM.pdf"]
    assert all(item.status == "MATCH" for item in result.details)
