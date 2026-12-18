from PIL import Image, ImageDraw

from src.extractor import Extractor
from src.models import OCRWord, PDFTable
from src.ocr_table_extractor import OCRTableExtractor


def make_grid_image():
    image = Image.new("RGB", (800, 500), "white")
    draw = ImageDraw.Draw(image)
    x_lines = [50, 200, 600, 750]
    y_lines = [50, 150, 250, 350, 450]
    for y in y_lines:
        draw.line((x_lines[0], y, x_lines[-1], y), fill="black", width=3)
    for x in x_lines:
        draw.line((x, y_lines[0], x, y_lines[-1]), fill="black", width=3)
    return image


def test_ocr_table_extractor_reconstructs_cells_and_provenance():
    image = make_grid_image()
    words = [
        OCRWord("STT", 0.99, (80, 80, 150, 120)),
        OCRWord("Tên doanh nghiệp", 0.95, (230, 80, 560, 120)),
        OCRWord("Địa chỉ", 0.95, (625, 80, 730, 120)),
        OCRWord("1", 0.99, (100, 180, 150, 220)),
        OCRWord("Công ty Mẫu", 0.88, (230, 180, 560, 220)),
        OCRWord("Địa chỉ A", 0.91, (625, 180, 730, 220)),
        OCRWord("2", 0.99, (100, 280, 150, 320)),
        OCRWord("Công ty B", 0.87, (230, 280, 560, 320)),
        OCRWord("Địa chỉ B", 0.90, (625, 280, 730, 320)),
    ]

    tables = OCRTableExtractor().extract(
        image,
        words,
        file_name="scan.pdf",
        page_number=3,
        engine="tesseract",
        rotation_degrees=90,
    )

    assert len(tables) == 1
    table = tables[0]
    assert table.extraction_method == "ocr_grid"
    assert table.rows[0] == ["STT", "Tên doanh nghiệp", "Địa chỉ"]
    assert table.rows[1] == ["1", "Công ty Mẫu", "Địa chỉ A"]
    assert table.cell_confidences[1][1] == 0.88
    assert table.cell_bboxes[1][1] == (230.0, 180.0, 560.0, 220.0)
    assert table.rotation_degrees == 90
    assert len(table.grid_signature) == 4


def test_ocr_table_extractor_does_not_invent_grid_without_rules():
    image = Image.new("RGB", (800, 500), "white")
    assert OCRTableExtractor().extract(
        image,
        [],
        file_name="unstructured.pdf",
        page_number=1,
        engine="tesseract",
        rotation_degrees=0,
    ) == []


def test_ocr_table_extractor_merges_close_double_rules_at_high_render_dpi():
    # Simulate a scanned table where one horizontal rule appears as a close
    # double line. This was observed as duplicate y-coordinates at 150/180 DPI.
    image = Image.new("RGB", (1600, 1200), "white")
    draw = ImageDraw.Draw(image)
    x0, x1 = 100, 1500
    y_lines = [100, 300, 500, 700, 1000]
    x_lines = [100, 350, 800, 1200, 1500]
    for y in y_lines:
        draw.line((x0, y, x1, y), fill="black", width=3)
    # Two nearby strokes represent one printed boundary, not two table rows.
    draw.line((x0, 706, x1, 706), fill="black", width=2)
    for x in x_lines:
        draw.line((x, y_lines[0], x, y_lines[-1]), fill="black", width=3)

    grid = OCRTableExtractor().detect_grid(image)

    assert grid is not None
    assert grid.column_count == 4
    assert grid.row_count == 4


def test_name_only_ocr_mapping_keeps_cell_confidence_and_source_bbox():
    table = PDFTable(
        file_name="scan.pdf",
        page_number=3,
        table_index=0,
        rows=[
            ["STT", "Tên doanh nghiệp", None],
            ["1", "Công ty Mẫu", None],
        ],
        extraction_method="ocr_grid",
        engine="tesseract",
        cell_confidences=[[0.99, 0.95, None], [0.99, 0.88, None]],
        cell_bboxes=[[None, None, None], [None, (230, 180, 560, 220), None]],
        grid_signature=(0.0, 0.2, 0.8, 1.0),
        rotation_degrees=90,
    )
    extractor = Extractor()
    mapping = extractor.infer_table_mapping(table, require_address=False)

    assert mapping is not None
    assert mapping.name_columns == [1]
    assert mapping.address_columns == []
    assert mapping.serial_column == 0

    records = extractor.extract_table_records(table, mapping=mapping)
    assert len(records) == 1
    record = records[0]
    assert record.fields["company_name"] == "Công ty Mẫu"
    assert record.confidence == 0.88
    source = record.sources["company_name"]
    assert source.page_number == 3
    assert source.bbox == (230, 180, 560, 220)
    assert source.bbox_coordinate_space == "rotated_ocr_image_px"
    assert source.rotation_degrees == 90


def test_continuation_mapping_reuses_only_compatible_grid_and_serial_column():
    extractor = Extractor()
    prior = PDFTable(
        file_name="scan.pdf", page_number=4, table_index=0,
        rows=[["STT", "Tên doanh nghiệp", "Địa chỉ"], ["1", "A", "B"]],
        extraction_method="ocr_grid",
        grid_signature=(0.0, 0.2, 0.8, 1.0),
    )
    previous_mapping = extractor.infer_table_mapping(prior)
    assert previous_mapping is not None

    continuation = PDFTable(
        file_name="scan.pdf", page_number=3, table_index=0,
        rows=[[None, "Nhóm ngành", None], ["1", "Công ty Mẫu", "Địa chỉ A"]],
        extraction_method="ocr_grid",
        grid_signature=(0.0, 0.21, 0.79, 1.0),
    )
    mapping = extractor.infer_continuation_mapping(
        continuation,
        previous_mapping=previous_mapping,
        previous_signature=prior.grid_signature,
    )
    assert mapping is not None
    assert mapping.header_row_index is None
    assert mapping.serial_column == 0

    records = extractor.extract_table_records(continuation, mapping=mapping)
    assert len(records) == 1
    assert records[0].fields["company_name"] == "Công ty Mẫu"

    incompatible = PDFTable(
        file_name="scan.pdf", page_number=5, table_index=0,
        rows=[["1", "Công ty Khác", "Địa chỉ B"]],
        extraction_method="ocr_grid",
        grid_signature=(0.0, 0.3, 0.8, 1.0),
    )
    assert extractor.infer_continuation_mapping(
        incompatible,
        previous_mapping=previous_mapping,
        previous_signature=prior.grid_signature,
    ) is None


def test_manual_ocr_mapping_extracts_rows_when_header_is_unreadable():
    table = PDFTable(
        file_name="seal_obscured_scan.pdf",
        page_number=3,
        table_index=0,
        rows=[
            [None, None, None, None],
            [None, None, None, None],
            ["1", "Công ty Alpha", "Đường A", "Công nghiệp"],
            ["2", "Công ty Beta", "Đường B", "Công nghiệp"],
        ],
        extraction_method="ocr_grid",
        engine="tesseract",
        cell_confidences=[
            [None, None, None, None],
            [None, None, None, None],
            [0.99, 0.91, 0.88, 0.9],
            [0.99, 0.93, 0.89, 0.9],
        ],
        grid_signature=(0.0, 0.05, 0.27, 0.58, 1.0),
        rotation_degrees=270,
    )
    extractor = Extractor()
    mapping = extractor.manual_ocr_mapping(
        table, name_column=1, address_column=2, serial_column=0
    )
    records = extractor.extract_table_records(table, mapping=mapping)

    assert [record.fields["company_name"] for record in records] == [
        "Công ty Alpha", "Công ty Beta"
    ]
    assert records[0].fields["address"] == "Đường A"
    assert records[0].confidence == 0.91


def test_manual_ocr_mapping_rejects_native_table_and_invalid_columns():
    import pytest

    native = PDFTable(
        file_name="native.pdf", page_number=1, table_index=0,
        rows=[["STT", "Tên doanh nghiệp"]], extraction_method="pdfplumber",
    )
    with pytest.raises(ValueError, match="chỉ áp dụng cho bảng OCR"):
        Extractor.manual_ocr_mapping(native, name_column=1)

    scan = PDFTable(
        file_name="scan.pdf", page_number=1, table_index=0,
        rows=[["1", "Tên"]], extraction_method="ocr_grid",
    )
    with pytest.raises(ValueError, match="vượt phạm vi"):
        Extractor.manual_ocr_mapping(scan, name_column=3)


def test_ocr_serial_parser_accepts_punctuation_around_number_only():
    assert Extractor._serial("[1 |") is True
    assert Extractor._serial("| 15") is True
    assert Extractor._serial("15.") is True
    assert Extractor._serial("L9") is False
    assert Extractor._serial("Công ty 2") is False


def test_manual_ocr_mapping_can_disable_serial_filter_without_treating_header_as_record():
    table = PDFTable(
        file_name="scan.pdf", page_number=3, table_index=0,
        rows=[
            ["STT", "SLT ~~ Tên doanh nghiệp", "Địa chỉ"],
            [None, "— —", None],
            [None, "Công ty Alpha", "Đường A"],
            [None, "Công ty Beta", "Đường B"],
        ],
        extraction_method="ocr_grid",
        cell_confidences=[[0.9, 0.6, 0.9], [None, 0.3, None], [None, 0.9, 0.9], [None, 0.9, 0.9]],
    )
    mapping = Extractor.manual_ocr_mapping(
        table, name_column=1, address_column=2, serial_column=None
    )
    records = Extractor().extract_table_records(table, mapping=mapping)
    assert [record.fields["company_name"] for record in records] == [
        "Công ty Alpha", "Công ty Beta"
    ]


def test_cell_text_groups_slightly_misaligned_words_before_left_to_right_sort():
    words = [
        OCRWord("WILMAR", 0.95, (130, 2, 190, 18)),
        OCRWord("Công", 0.95, (10, 0, 48, 16)),
        OCRWord("AGRO", 0.95, (200, 4, 250, 20)),
        OCRWord("TNHH", 0.95, (55, 6, 110, 22)),
        OCRWord("VIỆT", 0.95, (260, 1, 300, 17)),
        OCRWord("NAM", 0.95, (305, 3, 345, 19)),
    ]

    text, confidence, bbox = OCRTableExtractor._cell_text(words)

    assert text == "Công TNHH WILMAR AGRO VIỆT NAM"
    assert confidence == 0.95
    assert bbox == (10, 0, 345, 22)


def test_cell_text_keeps_multiline_order_top_to_bottom_and_left_to_right():
    words = [
        OCRWord("Việt", 0.9, (80, 30, 120, 46)),
        OCRWord("Công", 0.9, (10, 0, 45, 16)),
        OCRWord("Nam", 0.9, (125, 31, 165, 47)),
        OCRWord("ty", 0.9, (50, 2, 68, 18)),
    ]

    text, _, _ = OCRTableExtractor._cell_text(words)

    assert text == "Công ty Việt Nam"
