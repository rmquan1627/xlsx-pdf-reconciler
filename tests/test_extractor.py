from src.extractor import Extractor
from src.models import PDFTable


def test_infer_columns_and_extract_pdf_records():
    table = PDFTable(
        file_name="list.pdf",
        page_number=3,
        table_index=0,
        rows=[
            ["STT", "Tên cơ sở", "Địa chỉ", "Lĩnh vực"],
            ["1", "Công ty Ánh Dương", "Số 1 đường A", "Công nghiệp"],
            ["2", "Công ty Bình Minh", "Số 2 đường B", "Công nghiệp"],
        ],
    )
    extractor = Extractor()
    mapping = extractor.infer_table_mapping(table)
    assert mapping is not None
    assert mapping.name_columns == [1]
    assert mapping.address_columns == [2]
    records = extractor.extract_table_records(table, mapping=mapping)
    assert len(records) == 2
    assert records[0].fields["company_name"] == "Công ty Ánh Dương"
    assert records[1].fields["address"] == "Số 2 đường B"
    assert records[0].sources["company_name"].page_number == 3


def test_infer_columns_supports_merged_header_cells():
    table = PDFTable(
        file_name="merged.pdf",
        page_number=1,
        table_index=0,
        rows=[
            ["STT", "Tên cơ sở", "", "", "Địa chỉ", "", "", "Lĩnh vực"],
            ["1", "", "Công ty Cổ phần Ánh Dương", "", "KCN An Hiệp", "xã Phú Túc", "", "Công nghiệp"],
        ],
    )
    mapping = Extractor().infer_table_mapping(table)
    assert mapping is not None
    assert mapping.name_columns == [1, 2, 3]
    assert mapping.address_columns == [4, 5, 6]
    rows = Extractor().extract_table_records(table, mapping=mapping)
    assert rows[0].fields["company_name"] == "Công ty Cổ phần Ánh Dương"
    assert rows[0].fields["address"] == "KCN An Hiệp xã Phú Túc"


def test_ocr_text_mention_keeps_page_source_and_snippet():
    from src.extractor import Extractor
    from src.models import ExcelRow, PDFPage, SourceReference

    row = ExcelRow(
        row_number=2,
        values={"Tên khách hàng": "Công ty Ánh Dương"},
        sources={"Tên khách hàng": SourceReference("xlsx", "a.xlsx", "Khách hàng", 2, "Tên khách hàng")},
    )
    page = PDFPage(
        file_name="scan.pdf", page_number=5, text="01 Công ty Ánh Dương, địa chỉ tại ...",
        extraction_method="ocr", native_text_chars=0, ocr_engine="tesseract", ocr_confidence=0.93,
    )
    mentions = Extractor().find_ocr_mentions([row], excel_key_column="Tên khách hàng", pages=[page])
    assert len(mentions) == 1
    assert "Công ty Ánh Dương" in mentions[0].raw_snippet
    assert mentions[0].source.page_number == 5


def test_custom_header_aliases_are_supported():
    from src.models import PDFTable

    extractor = Extractor(name_aliases=["Đơn vị sử dụng"], address_aliases=["Vị trí cơ sở"])
    table = PDFTable(
        file_name="custom.pdf", page_number=2, table_index=0,
        rows=[["STT", "Đơn vị sử dụng", "Vị trí cơ sở"], ["1", "Công ty Mẫu", "Địa chỉ mẫu"]],
    )
    mapping = extractor.infer_table_mapping(table)
    assert mapping is not None
    records = extractor.extract_table_records(table, mapping=mapping)
    assert records[0].fields["company_name"] == "Công ty Mẫu"
    assert records[0].fields["address"] == "Địa chỉ mẫu"


def test_native_continuation_reuses_header_on_immediately_following_page():
    extractor = Extractor()
    first_page = PDFTable(
        file_name="native.pdf",
        page_number=3,
        table_index=0,
        rows=[
            ["STT", "Tên cơ sở", "Địa chỉ", "Lĩnh vực"],
            ["1", "Công ty Alpha", "Đường A", "Công nghiệp"],
        ],
        extraction_method="pdfplumber",
    )
    previous_mapping = extractor.infer_table_mapping(first_page)
    assert previous_mapping is not None

    continuation = PDFTable(
        file_name="native.pdf",
        page_number=4,
        table_index=0,
        rows=[
            ["2", "Công ty Beta", "Đường B", "Công nghiệp"],
            ["3", "Công ty Gamma", "Đường C", "Công nghiệp"],
        ],
        extraction_method="pdfplumber",
    )
    mapping = extractor.infer_native_continuation_mapping(
        continuation,
        previous_mapping=previous_mapping,
        previous_column_count=4,
        previous_page_number=3,
    )

    assert mapping is not None
    assert mapping.header_row_index is None
    records = extractor.extract_table_records(continuation, mapping=mapping)
    assert [record.fields["company_name"] for record in records] == [
        "Công ty Beta", "Công ty Gamma"
    ]


def test_native_continuation_rejects_page_gap_column_mismatch_and_non_serial_first_row():
    extractor = Extractor()
    header = PDFTable(
        file_name="native.pdf", page_number=3, table_index=0,
        rows=[["STT", "Tên cơ sở", "Địa chỉ"], ["1", "Công ty Alpha", "Đường A"]],
        extraction_method="pdfplumber",
    )
    previous_mapping = extractor.infer_table_mapping(header)
    assert previous_mapping is not None

    def attempt(table, columns=3, page=3):
        return extractor.infer_native_continuation_mapping(
            table,
            previous_mapping=previous_mapping,
            previous_column_count=columns,
            previous_page_number=page,
        )

    page_gap = PDFTable(
        file_name="native.pdf", page_number=5, table_index=0,
        rows=[["2", "Công ty Beta", "Đường B"]], extraction_method="pdfplumber",
    )
    wrong_width = PDFTable(
        file_name="native.pdf", page_number=4, table_index=0,
        rows=[["2", "Công ty Beta", "Đường B", "Khác", "Cột thừa"]], extraction_method="pdfplumber",
    )
    not_data = PDFTable(
        file_name="native.pdf", page_number=4, table_index=0,
        rows=[["STT", "Tên cơ sở", "Địa chỉ"]], extraction_method="pdfplumber",
    )

    assert attempt(page_gap) is None
    assert attempt(wrong_width) is None
    assert attempt(not_data) is None


def test_extract_table_records_skips_numeric_column_legend_row():
    table = PDFTable(
        file_name="appendix.pdf", page_number=3, table_index=0,
        rows=[
            ["STT", "Tên cơ sở", "Địa chỉ", "Lĩnh vực"],
            ["(1)", "(2)", "(4)", "(5)"],
            ["1", "Công ty Alpha", "Đường A", "Công nghiệp"],
            ["2", "Công ty Beta", "Đường B", "Công nghiệp"],
        ],
        extraction_method="pdfplumber",
    )
    mapping = Extractor().infer_table_mapping(table)
    assert mapping is not None
    records = Extractor().extract_table_records(table, mapping=mapping)
    assert [record.fields["company_name"] for record in records] == [
        "Công ty Alpha", "Công ty Beta"
    ]


def test_extract_document_tables_reuses_native_mapping_across_pages():
    tables = [
        PDFTable(
            file_name="native.pdf", page_number=3, table_index=0,
            rows=[
                ["STT", "Tên cơ sở", "Địa chỉ", "Lĩnh vực"],
                ["1", "Công ty Alpha", "Đường A", "Công nghiệp"],
                ["2", "Công ty Beta", "Đường B", "Công nghiệp"],
            ],
            extraction_method="pdfplumber",
        ),
        PDFTable(
            file_name="native.pdf", page_number=4, table_index=0,
            rows=[
                ["3", "Công ty Gamma", "Đường C", "Công nghiệp"],
                ["4", "Công ty Delta", "Đường D", "Công nghiệp"],
            ],
            extraction_method="pdfplumber",
        ),
    ]

    result = Extractor().extract_document_tables(tables, require_address=False)

    assert result.recognized_table_count == 2
    assert [record.fields["company_name"] for record in result.records] == [
        "Công ty Alpha", "Công ty Beta", "Công ty Gamma", "Công ty Delta"
    ]
    assert result.unmapped_ocr_tables == []


def test_extract_document_tables_keeps_native_continuation_conservative():
    tables = [
        PDFTable(
            file_name="native.pdf", page_number=3, table_index=0,
            rows=[["STT", "Tên cơ sở", "Địa chỉ"], ["1", "Công ty Alpha", "Đường A"]],
            extraction_method="pdfplumber",
        ),
        PDFTable(
            file_name="native.pdf", page_number=5, table_index=0,
            rows=[["2", "Công ty Beta", "Đường B"]],
            extraction_method="pdfplumber",
        ),
    ]

    result = Extractor().extract_document_tables(tables)

    assert result.recognized_table_count == 1
    assert [record.fields["company_name"] for record in result.records] == ["Công ty Alpha"]
