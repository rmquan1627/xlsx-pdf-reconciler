from io import BytesIO

import fitz

from src.pdf_reader import PDFReader


def make_pdf(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def test_pdf_reader_uses_native_text_without_ocr():
    payload = make_pdf("Danh sach co so su dung nang luong trong diem. " * 4)
    result = PDFReader().read_pdf(payload, file_name="native.pdf", ocr_service=None)
    assert result.page_count == 1
    assert result.pages[0].extraction_method == "native_text"
    assert "Danh sach" in result.pages[0].text


def test_pdf_reader_marks_scanned_page_when_no_ocr_service():
    doc = fitz.open()
    doc.new_page()
    payload = doc.tobytes()
    doc.close()
    result = PDFReader().read_pdf(payload, file_name="scan.pdf", ocr_service=None)
    assert result.pages[0].extraction_method == "no_text"
    assert result.pages[0].error


def make_blank_pdf() -> bytes:
    doc = fitz.open()
    doc.new_page(width=400, height=600)
    payload = doc.tobytes()
    doc.close()
    return payload


class FakeOCRService:
    def __init__(self, confidence_by_rotation=None, rotation_degrees=0, fail_by_rotation=None):
        from src.models import OCRResult

        self.OCRResult = OCRResult
        self.confidence_by_rotation = confidence_by_rotation or {rotation_degrees: 0.95}
        self.fail_by_rotation = set(fail_by_rotation or ())
        self.rotation_degrees = rotation_degrees
        self.calls = []

    def recognize(self, image):
        self.calls.append(self.rotation_degrees)
        if self.rotation_degrees in self.fail_by_rotation:
            raise RuntimeError(f"Synthetic OCR failure at {self.rotation_degrees} degrees")
        confidence = self.confidence_by_rotation[self.rotation_degrees]
        return self.OCRResult(
            text=f"OCR angle {self.rotation_degrees}",
            words=[],
            engine="fake-ocr",
            mean_confidence=confidence,
            rotation_applied=self.rotation_degrees,
        )


class FakeOCRTableExtractor:
    def __init__(self):
        from src.models import PDFTable

        self.PDFTable = PDFTable
        self.calls = []

    def extract(self, image, words, **kwargs):
        self.calls.append((image.size, kwargs))
        return [
            self.PDFTable(
                file_name=kwargs["file_name"],
                page_number=kwargs["page_number"],
                table_index=0,
                rows=[["STT", "Tên doanh nghiệp", "Địa chỉ"]],
                extraction_method="ocr_grid",
                engine=kwargs["engine"],
                rotation_degrees=kwargs["rotation_degrees"],
            )
        ]


def test_pdf_reader_keeps_ocr_page_and_appends_reconstructed_table():
    table_extractor = FakeOCRTableExtractor()
    ocr = FakeOCRService(rotation_degrees=90)
    result = PDFReader(
        min_native_text_chars=100,
        render_dpi=72,
        ocr_table_extractor=table_extractor,
    ).read_pdf(
        make_blank_pdf(),
        file_name="scan.pdf",
        ocr_service=ocr,
        include_tables=True,
    )

    assert result.pages[0].extraction_method == "ocr"
    assert result.pages[0].ocr_rotation_degrees == 90
    assert len(result.tables) == 1
    assert result.tables[0].extraction_method == "ocr_grid"
    assert result.tables[0].rotation_degrees == 90
    assert len(table_extractor.calls) == 1


def test_pdf_reader_retries_opposite_orientation_only_when_confidence_improves():
    ocr = FakeOCRService(confidence_by_rotation={90: 0.45, 270: 0.62}, rotation_degrees=90)
    result = PDFReader(
        min_native_text_chars=100,
        render_dpi=72,
        orientation_retry_threshold=0.60,
        orientation_retry_min_improvement=0.08,
    ).read_pdf(
        make_blank_pdf(),
        file_name="rotated_scan.pdf",
        ocr_service=ocr,
        include_tables=False,
    )

    assert ocr.calls == [90, 270]
    assert ocr.rotation_degrees == 90  # Reader restores the configured base rotation.
    assert result.pages[0].ocr_rotation_degrees == 270
    assert result.pages[0].ocr_orientation_retried is True
    assert any("thử lại" in warning for warning in result.warnings)


def test_pdf_reader_keeps_first_ocr_result_when_orientation_retry_fails():
    ocr = FakeOCRService(
        confidence_by_rotation={90: 0.45},
        rotation_degrees=90,
        fail_by_rotation={270},
    )
    result = PDFReader(
        min_native_text_chars=100,
        render_dpi=72,
        orientation_retry_threshold=0.60,
    ).read_pdf(
        make_blank_pdf(),
        file_name="retry_failure.pdf",
        ocr_service=ocr,
        include_tables=False,
    )

    assert ocr.calls == [90, 270]
    assert ocr.rotation_degrees == 90
    assert result.pages[0].extraction_method == "ocr"
    assert result.pages[0].text == "OCR angle 90"
    assert result.pages[0].ocr_confidence == 0.45
    assert result.pages[0].ocr_orientation_retried is False
    assert any("thử lại OCR" in warning and "giữ kết quả" in warning for warning in result.warnings)


def test_pdf_reader_does_not_build_ocr_tables_when_disabled():
    table_extractor = FakeOCRTableExtractor()
    ocr = FakeOCRService(rotation_degrees=0)
    result = PDFReader(
        min_native_text_chars=100,
        render_dpi=72,
        ocr_table_extractor=table_extractor,
    ).read_pdf(
        make_blank_pdf(),
        file_name="scan.pdf",
        ocr_service=ocr,
        include_tables=False,
    )

    assert result.tables == []
    assert table_extractor.calls == []


def test_pdf_reader_accepts_page_rotation_override_and_restores_file_rotation():
    import fitz

    document = fitz.open()
    document.new_page(width=400, height=600)
    document.new_page(width=400, height=600)
    payload = document.tobytes()
    document.close()

    ocr = FakeOCRService(
        confidence_by_rotation={90: 0.9, 270: 0.9},
        rotation_degrees=90,
    )
    result = PDFReader(min_native_text_chars=100, render_dpi=72).read_pdf(
        payload,
        file_name="mixed_orientation.pdf",
        ocr_service=ocr,
        include_tables=False,
        ocr_rotation_overrides={2: 270},
    )

    assert ocr.calls == [90, 270]
    assert ocr.rotation_degrees == 90
    assert [page.ocr_rotation_degrees for page in result.pages] == [90, 270]


def test_pdf_reader_rejects_invalid_page_rotation_override():
    import pytest

    with pytest.raises(ValueError, match="Cấu hình xoay trang không hợp lệ"):
        PDFReader().read_pdf(
            make_blank_pdf(),
            file_name="scan.pdf",
            ocr_service=FakeOCRService(),
            ocr_rotation_overrides={2: 180},
        )


def test_pdf_reader_can_limit_ocr_to_selected_scanned_pages():
    doc = fitz.open()
    doc.new_page(width=400, height=600)
    doc.new_page(width=400, height=600)
    payload = doc.tobytes()
    doc.close()
    ocr = FakeOCRService(rotation_degrees=90)

    result = PDFReader(
        min_native_text_chars=100,
        render_dpi=72,
    ).read_pdf(
        payload,
        file_name="selected_pages.pdf",
        ocr_service=ocr,
        include_tables=False,
        ocr_page_numbers={2},
    )

    assert [page.extraction_method for page in result.pages] == ["no_text", "ocr"]
    assert len(ocr.calls) == 1
    assert result.pages[0].error and "bỏ qua có chủ đích" in result.pages[0].error


def test_pdf_reader_rejects_out_of_range_ocr_page_selection():
    import pytest

    payload = make_blank_pdf()
    with pytest.raises(ValueError, match="Danh sách trang OCR không hợp lệ"):
        PDFReader().read_pdf(
            payload,
            file_name="selected_pages.pdf",
            ocr_service=FakeOCRService(),
            ocr_page_numbers={2},
        )


def test_pdf_reader_auto_detects_best_of_four_page_orientations() -> None:
    from src.models import OCRResult

    class OrientationOCR:
        def __init__(self):
            self.rotation_degrees = 0
            self.calls = []

        def recognize(self, image):
            self.calls.append(self.rotation_degrees)
            payload = {
                0: ("short", 0.99),
                90: ("medium content " * 8, 0.82),
                180: ("readable table row content " * 30, 0.90),
                270: ("few", 0.98),
            }
            text, confidence = payload[self.rotation_degrees]
            return OCRResult(
                text=text,
                words=[],
                engine="fake-ocr",
                mean_confidence=confidence,
                rotation_applied=self.rotation_degrees,
            )

    ocr = OrientationOCR()
    result = PDFReader(min_native_text_chars=100, render_dpi=72).read_pdf(
        make_blank_pdf(),
        file_name="unknown-province.pdf",
        ocr_service=ocr,
        include_tables=False,
        auto_detect_orientation=True,
    )

    assert ocr.calls == [0, 90, 180, 270, 0, 90, 180, 270, 180]
    assert ocr.rotation_degrees == 0
    assert result.pages[0].ocr_rotation_degrees == 180
    assert result.pages[0].ocr_orientation_retried is True
    assert any("tự chọn góc xoay 180°" in warning for warning in result.warnings)


def test_pdf_reader_auto_orientation_keeps_success_when_one_rotation_fails() -> None:
    class PartialOrientationOCR(FakeOCRService):
        def recognize(self, image):
            self.calls.append(self.rotation_degrees)
            if self.rotation_degrees == 90:
                raise RuntimeError("rotation failed")
            from src.models import OCRResult
            text = "company name address " * (20 if self.rotation_degrees == 270 else 2)
            confidence = 0.88 if self.rotation_degrees == 270 else 0.95
            return OCRResult(
                text=text,
                words=[],
                engine="fake-ocr",
                mean_confidence=confidence,
                rotation_applied=self.rotation_degrees,
            )

    ocr = PartialOrientationOCR(rotation_degrees=0)
    result = PDFReader(min_native_text_chars=100, render_dpi=72).read_pdf(
        make_blank_pdf(),
        file_name="partial-rotations.pdf",
        ocr_service=ocr,
        include_tables=False,
        auto_detect_orientation=True,
    )
    assert result.pages[0].extraction_method == "ocr"
    assert result.pages[0].ocr_rotation_degrees == 270
    assert 90 in ocr.calls
    assert any("hướng 90° không đọc được" in warning for warning in result.warnings)
    assert ocr.rotation_degrees == 0


def test_pdf_reader_auto_detects_horizontal_mirror_transform():
    from src.models import OCRResult

    class MirrorOCR:
        def __init__(self):
            self.rotation_degrees = 0
            self.flip_horizontal = False
            self.calls = []

        def recognize(self, image):
            self.calls.append((self.rotation_degrees, self.flip_horizontal))
            is_target = self.rotation_degrees == 270 and self.flip_horizontal
            text = "readable company address table " * (25 if is_target else 2)
            return OCRResult(
                text=text,
                words=[],
                engine="fake-ocr",
                mean_confidence=0.91 if is_target else 0.88,
                rotation_applied=self.rotation_degrees,
                flip_horizontal=self.flip_horizontal,
            )

    ocr = MirrorOCR()
    result = PDFReader(min_native_text_chars=100, render_dpi=72).read_pdf(
        make_blank_pdf(), file_name="mirrored.pdf", ocr_service=ocr,
        include_tables=False, auto_detect_orientation=True,
    )
    assert len(ocr.calls) == 9  # Eight low-resolution probes + one full-resolution OCR.
    assert (270, True) in ocr.calls
    assert result.pages[0].ocr_rotation_degrees == 270
    assert result.pages[0].ocr_flip_horizontal is True
    assert ocr.rotation_degrees == 0
    assert ocr.flip_horizontal is False
    assert any("lật ngang" in warning for warning in result.warnings)


def test_pdf_reader_preserves_technical_reason_when_all_ocr_orientations_fail():
    class BrokenOCR:
        def __init__(self):
            self.rotation_degrees = 0
            self.flip_horizontal = False

        def recognize(self, image):
            from src.ocr_service import OCRUnavailableError
            raise OCRUnavailableError("Không tìm thấy tesseract.exe; kiểm tra PATH/TESSERACT_CMD.")

    result = PDFReader(min_native_text_chars=100, render_dpi=72).read_pdf(
        make_blank_pdf(),
        file_name="scan.pdf",
        ocr_service=BrokenOCR(),
        include_tables=False,
        auto_detect_orientation=True,
    )

    assert result.pages[0].extraction_method == "ocr_error"
    assert "OCR thất bại ở cả 8 hướng" in result.pages[0].error
    assert "Không tìm thấy tesseract.exe" in result.pages[0].error
    assert "Không tìm thấy tesseract.exe" in result.warnings[0]


def test_pdf_reader_orientation_probe_uses_lower_resolution_then_full_resolution():
    from src.models import OCRResult

    class ImageSizeOCR:
        def __init__(self):
            self.rotation_degrees = 0
            self.flip_horizontal = False
            self.image_sizes = []

        def recognize(self, image):
            self.image_sizes.append(image.size)
            return OCRResult(
                text="company name address " * 20,
                words=[],
                engine="fake-ocr",
                mean_confidence=0.9,
                rotation_applied=self.rotation_degrees,
                flip_horizontal=self.flip_horizontal,
            )

    ocr = ImageSizeOCR()
    result = PDFReader(
        min_native_text_chars=100,
        render_dpi=180,
        orientation_probe_dpi=90,
    ).read_pdf(
        make_blank_pdf(),
        file_name="probe.pdf",
        ocr_service=ocr,
        include_tables=False,
        auto_detect_orientation=True,
    )

    assert len(ocr.image_sizes) == 9
    assert len(set(ocr.image_sizes[:8])) == 1
    assert ocr.image_sizes[8][0] > ocr.image_sizes[0][0]
    assert result.pages[0].extraction_method == "ocr"


def test_pdf_reader_uses_osd_first_without_eight_orientation_fanout():
    from src.models import OCRResult

    class OSDOCR:
        def __init__(self):
            self.rotation_degrees = 0
            self.flip_horizontal = False
            self.detect_calls = 0
            self.recognize_calls = []

        def detect_orientation(self, image):
            self.detect_calls += 1
            return 270, 9.5

        def recognize(self, image):
            self.recognize_calls.append((self.rotation_degrees, self.flip_horizontal, image.size))
            return OCRResult(
                text="Công ty doanh nghiệp địa chỉ bảng danh sách " * 20,
                words=[], engine="fake-osd", mean_confidence=0.91,
                rotation_applied=self.rotation_degrees,
                flip_horizontal=self.flip_horizontal,
            )

    ocr = OSDOCR()
    result = PDFReader(min_native_text_chars=100, render_dpi=150, orientation_probe_dpi=96).read_pdf(
        make_blank_pdf(), file_name="osd.pdf", ocr_service=ocr,
        include_tables=False, auto_detect_orientation=True,
    )
    assert result.pages[0].extraction_method == "ocr"
    assert result.pages[0].ocr_rotation_degrees == 270
    assert ocr.detect_calls == 1
    assert len(ocr.recognize_calls) == 2  # One low-DPI probe plus one full-DPI OCR.
    assert ocr.recognize_calls[0][2] != ocr.recognize_calls[1][2]
    assert any("OSD: hướng đề xuất 270°" in item for item in result.warnings)


def test_pdf_reader_prefers_explicit_page_rotation_when_osd_is_weak():
    from src.models import OCRResult

    class WeakOSDOCR:
        def __init__(self):
            self.rotation_degrees = 90
            self.flip_horizontal = False
            self.calls = []

        def detect_orientation(self, image):
            return 0, 0.3

        def recognize(self, image):
            self.calls.append(self.rotation_degrees)
            return OCRResult(
                text="Danh sách doanh nghiệp địa chỉ " * 20,
                words=[], engine="fake-osd", mean_confidence=0.9,
                rotation_applied=self.rotation_degrees,
                flip_horizontal=self.flip_horizontal,
            )

    ocr = WeakOSDOCR()
    result = PDFReader(min_native_text_chars=100, render_dpi=72).read_pdf(
        make_blank_pdf(), file_name="override.pdf", ocr_service=ocr,
        include_tables=False, auto_detect_orientation=True,
        ocr_rotation_overrides={1: 270},
    )
    assert result.pages[0].ocr_rotation_degrees == 270
    assert ocr.calls == [270, 270]  # One probe, then full-resolution OCR.


def test_pdf_reader_limits_osd_probe_timeout_and_restores_full_ocr_timeout():
    from PIL import Image
    from src.models import OCRResult

    class TimeoutAwareOSD:
        def __init__(self):
            self.rotation_degrees = 270
            self.flip_horizontal = False
            self.timeout_seconds = 45
            self.timeouts_seen = []

        def detect_orientation(self, image):
            self.timeouts_seen.append(self.timeout_seconds)
            return 0, 0.2

        def recognize(self, image):
            self.timeouts_seen.append(self.timeout_seconds)
            return OCRResult(
                text="Tên doanh nghiệp địa chỉ " * 20,
                words=[], engine="fake-osd", mean_confidence=0.91,
                rotation_applied=self.rotation_degrees,
                flip_horizontal=self.flip_horizontal,
            )

    service = TimeoutAwareOSD()
    PDFReader._recognize_with_osd(
        Image.new("RGB", (120, 80), "white"),
        service,
        base_rotation=270,
        page_override=None,
    )
    assert service.timeouts_seen
    assert all(timeout == 8 for timeout in service.timeouts_seen)
    assert service.timeout_seconds == 45
    assert service.rotation_degrees == 270
    assert service.flip_horizontal is False
