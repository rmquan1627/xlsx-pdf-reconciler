import pytest

from src.ocr_service import OCRUnavailableError, TesseractOCRService, _resolve_tesseract_command


def test_resolve_tesseract_command_uses_path_first(monkeypatch):
    monkeypatch.delenv("TESSERACT_CMD", raising=False)
    monkeypatch.setattr("src.ocr_service.shutil.which", lambda name: "/usr/bin/tesseract")
    assert _resolve_tesseract_command() == "/usr/bin/tesseract"


def test_resolve_tesseract_command_uses_common_windows_path(monkeypatch, tmp_path):
    executable = tmp_path / "Tesseract-OCR" / "tesseract.exe"
    executable.parent.mkdir()
    executable.write_text("placeholder", encoding="utf-8")
    monkeypatch.delenv("TESSERACT_CMD", raising=False)
    monkeypatch.setattr("src.ocr_service.shutil.which", lambda name: None)
    monkeypatch.setattr(
        "src.ocr_service._candidate_tesseract_paths",
        lambda: [executable],
    )
    assert _resolve_tesseract_command() == str(executable)


def test_tesseract_validation_reports_missing_vietnamese_language(monkeypatch):
    import pytesseract

    monkeypatch.delenv("TESSERACT_CMD", raising=False)
    monkeypatch.setattr("src.ocr_service.shutil.which", lambda name: "/usr/bin/tesseract")
    monkeypatch.setattr(pytesseract, "get_tesseract_version", lambda: "5.5.0")
    monkeypatch.setattr(pytesseract, "get_languages", lambda config="": ["eng"])

    with pytest.raises(OCRUnavailableError, match="thiếu language pack: vie"):
        TesseractOCRService(language="vie+eng", validate_installation=True)


def test_tesseract_validation_reports_missing_binary(monkeypatch):
    import pytesseract
    from pytesseract.pytesseract import TesseractNotFoundError

    monkeypatch.delenv("TESSERACT_CMD", raising=False)
    monkeypatch.setattr("src.ocr_service.shutil.which", lambda name: None)
    monkeypatch.setattr("src.ocr_service._candidate_tesseract_paths", lambda: [])
    monkeypatch.setattr(
        pytesseract,
        "get_tesseract_version",
        lambda: (_ for _ in ()).throw(TesseractNotFoundError()),
    )

    with pytest.raises(OCRUnavailableError, match="Không tìm thấy Tesseract OCR"):
        TesseractOCRService(language="vie+eng", validate_installation=True)


def test_tesseract_recognize_surfaces_timeout_message(monkeypatch):
    import pytesseract
    from PIL import Image

    service = TesseractOCRService(validate_installation=False, timeout_seconds=12)
    monkeypatch.setattr(
        pytesseract,
        "image_to_data",
        lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("Tesseract process timeout")),
    )

    with pytest.raises(OCRUnavailableError, match="vượt thời gian chờ 12 giây"):
        service.recognize(Image.new("RGB", (20, 20), "white"))


def test_tesseract_osd_maps_clockwise_correction_to_pillow_rotation(monkeypatch):
    import pytesseract

    service = TesseractOCRService(validate_installation=False, timeout_seconds=20)
    monkeypatch.setattr(
        pytesseract,
        "image_to_osd",
        lambda *args, **kwargs: "Page number: 0\nOrientation in degrees: 90\nRotate: 270\nOrientation confidence: 8.61\nScript: Latin\n",
    )
    from PIL import Image

    rotation, confidence = service.detect_orientation(Image.new("RGB", (80, 120), "white"))
    assert rotation == 90  # Pillow rotates counter-clockwise; Tesseract says clockwise correction.
    assert confidence == 8.61


def test_tesseract_osd_reports_malformed_output(monkeypatch):
    import pytesseract

    service = TesseractOCRService(validate_installation=False)
    monkeypatch.setattr(pytesseract, "image_to_osd", lambda *args, **kwargs: "not an OSD response")
    from PIL import Image
    with pytest.raises(OCRUnavailableError, match="OSD không trả về"):
        service.detect_orientation(Image.new("RGB", (80, 120), "white"))
