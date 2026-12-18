from src.matcher import Matcher
from src.models import ExcelRow, ExcelSheetData, PDFRecord, SourceReference


def excel_data(rows):
    return ExcelSheetData(
        file_name="customers.xlsx", sheet_name="Khách hàng", header_row=1,
        columns=["Tên khách hàng", "Địa chỉ"], rows=rows
    )


def excel_row(n, name, address):
    return ExcelRow(
        row_number=n,
        values={"Tên khách hàng": name, "Địa chỉ": address},
        sources={
            col: SourceReference("xlsx", "customers.xlsx", "Khách hàng", n, col)
            for col in ["Tên khách hàng", "Địa chỉ"]
        },
    )


def pdf_record(name, address, rid="p1", page=3):
    ref = SourceReference("pdf", "list.pdf", page_number=page, extraction_method="pdfplumber")
    return PDFRecord(
        record_id=rid, file_name="list.pdf", page_number=page,
        fields={"company_name": name, "address": address},
        sources={"company_name": ref, "address": ref},
    )


def test_exact_match_and_address_mismatch():
    data = excel_data([excel_row(2, "Công ty Ánh Dương", "Số 1 đường A")])
    records = [pdf_record("CONG TY ANH DUONG", "Số 9 đường A")]
    details = Matcher().reconcile(
        data, records, excel_key_column="Tên khách hàng",
        compare_fields=[
            {"field": "company_name", "excel_column": "Tên khách hàng", "pdf_field": "company_name"},
            {"field": "address", "excel_column": "Địa chỉ", "pdf_field": "address"},
        ], fuzzy_suggestions=False,
    )
    assert [d.status for d in details] == ["MATCH", "MISMATCH"]


def test_duplicate_company_names_are_disambiguated_by_exact_normalized_address():
    data = excel_data([excel_row(2, "Công ty Ánh Dương", "Số 2 đường B")])
    records = [
        pdf_record("Công ty Ánh Dương", "Số 1 đường A", rid="p1"),
        pdf_record("CONG TY ANH DUONG", "Số 2 đường B", rid="p2"),
    ]
    details = Matcher().reconcile(
        data, records, excel_key_column="Tên khách hàng",
        compare_fields=[
            {"field": "company_name", "excel_column": "Tên khách hàng", "pdf_field": "company_name"},
            {"field": "address", "excel_column": "Địa chỉ", "pdf_field": "address"},
        ],
        fuzzy_suggestions=False,
    )
    assert [item.status for item in details] == ["MATCH", "MATCH"]
    assert details[0].pdf_source.page_number == 3
    assert details[1].pdf_raw_value == "Số 2 đường B"


def test_exact_name_with_missing_address_is_review_not_match():
    data = excel_data([excel_row(2, "Công ty Ánh Dương", "Đường A")])
    records = [pdf_record("Công ty Ánh Dương", "")]
    details = Matcher().reconcile(
        data, records, excel_key_column="Tên khách hàng",
        compare_fields=[
            {"field": "company_name", "excel_column": "Tên khách hàng", "pdf_field": "company_name"},
            {"field": "address", "excel_column": "Địa chỉ", "pdf_field": "address"},
        ],
        fuzzy_suggestions=False,
    )
    assert [item.status for item in details] == ["MATCH", "REVIEW"]
    assert "Thiếu giá trị" in details[1].reason


def test_fuzzy_name_with_exact_address_remains_review():
    data = excel_data([excel_row(2, "Công ty Ánh Dương", "Số 1 đường A")])
    records = [pdf_record("Công ty Ánh Dươngg", "Số 1 đường A")]
    details = Matcher().reconcile(
        data, records, excel_key_column="Tên khách hàng",
        compare_fields=[
            {"field": "company_name", "excel_column": "Tên khách hàng", "pdf_field": "company_name"},
            {"field": "address", "excel_column": "Địa chỉ", "pdf_field": "address"},
        ],
        fuzzy_score_cutoff=70,
    )
    assert details[0].status == "REVIEW"
    assert details[0].suggested_candidates[0]["address_exact"] is True


def test_fuzzy_candidate_is_review_not_match():
    data = excel_data([excel_row(2, "Cong ty Anh Duong", "")])
    records = [pdf_record("Cong ty Anh Duongg", "")]
    details = Matcher().reconcile(data, records, excel_key_column="Tên khách hàng", fuzzy_score_cutoff=70)
    assert len(details) == 1
    assert details[0].status == "REVIEW"
    assert details[0].suggested_candidates


def test_duplicate_pdf_key_is_review():
    data = excel_data([excel_row(2, "Công ty Ánh Dương", "")])
    records = [pdf_record("Công ty Ánh Dương", "A", rid="p1"), pdf_record("CONG TY ANH DUONG", "B", rid="p2")]
    details = Matcher().reconcile(data, records, excel_key_column="Tên khách hàng")
    assert details[0].status == "REVIEW"


def test_missing_record_is_missing_in_pdf():
    data = excel_data([excel_row(2, "Công ty Không Có", "")])
    details = Matcher().reconcile(data, [], excel_key_column="Tên khách hàng", fuzzy_suggestions=False)
    assert details[0].status == "MISSING_IN_PDF"


def test_duplicate_excel_key_is_review():
    data = excel_data([
        excel_row(2, "Công ty Ánh Dương", "A"),
        excel_row(3, "CONG TY ANH DUONG", "B"),
    ])
    details = Matcher().reconcile(
        data, [pdf_record("Công ty Ánh Dương", "A")], excel_key_column="Tên khách hàng"
    )
    assert all(item.status == "REVIEW" for item in details)


def test_unmatched_excel_row_with_ocr_pages_is_not_missing():
    from src.models import PDFPage

    data = excel_data([excel_row(2, "Công ty Ánh Dương", "")])
    page = PDFPage(
        file_name="scan.pdf", page_number=3, text="some unrelated OCR content",
        extraction_method="ocr", native_text_chars=0, ocr_engine="tesseract", ocr_confidence=0.93,
    )
    details = Matcher().reconcile(
        data, [], excel_key_column="Tên khách hàng", ocr_pages=[page], fuzzy_suggestions=False
    )
    assert details[0].status == "REVIEW"
    assert details[0].pdf_raw_value is None
    assert details[0].match_method == "pdf_extraction_unverified"
    assert "trang PDF chưa trích xuất được thành bảng" in details[0].reason
    assert details[0].pdf_source is not None


def test_exact_ocr_grid_key_below_confidence_threshold_is_not_match():
    from src.models import SourceReference

    data = excel_data([excel_row(2, "Công ty Ánh Dương", "")])
    source = SourceReference(
        "pdf", "scan.pdf", page_number=3, table_index=0, table_row_number=2,
        extraction_method="ocr_grid", engine="tesseract", confidence=0.61,
        bbox=(200, 100, 500, 140), bbox_coordinate_space="rotated_ocr_image_px",
        rotation_degrees=90,
    )
    record = PDFRecord(
        record_id="ocr-row-1", file_name="scan.pdf", page_number=3,
        fields={"company_name": "Công ty Ánh Dương", "address": ""},
        sources={"company_name": source}, extraction_method="ocr_grid", confidence=0.61,
    )

    details = Matcher().reconcile(
        data, [record], excel_key_column="Tên khách hàng", fuzzy_suggestions=False,
        ocr_threshold=0.80,
    )

    assert len(details) == 1
    assert details[0].status == "OCR_LOW_CONF"
    assert details[0].match_method == "exact_normalized_key"
    assert details[0].pdf_source.rotation_degrees == 90


def test_unmatched_excel_row_with_unmapped_native_table_page_is_review():
    from src.models import PDFPage

    data = excel_data([excel_row(2, "Công ty chưa thấy", "")])
    page = PDFPage(
        file_name="native.pdf", page_number=5, text="Danh sach co so",
        extraction_method="native_text", native_text_chars=80,
    )
    details = Matcher().reconcile(
        data, [], excel_key_column="Tên khách hàng",
        unverified_pdf_pages=[page], fuzzy_suggestions=False,
    )
    assert details[0].status == "REVIEW"
    assert details[0].match_method == "pdf_extraction_unverified"
    assert details[0].pdf_source.page_number == 5
