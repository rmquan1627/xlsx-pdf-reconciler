from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class ClassificationInput:
    exact_key_found: bool = False
    ambiguous: bool = False
    fuzzy_suggestion_found: bool = False
    missing_pdf_value: bool = False
    values_equal: bool = False
    ocr_confidence: float | None = None
    ocr_threshold: float = 0.80
    unstructured_ocr_evidence: bool = False


class ResultClassifier:
    MATCH = "MATCH"
    MISMATCH = "MISMATCH"
    MISSING_IN_PDF = "MISSING_IN_PDF"
    MISSING_IN_XLSX = "MISSING_IN_XLSX"
    REVIEW = "REVIEW"
    OCR_LOW_CONF = "OCR_LOW_CONF"
    PARSE_ERROR = "PARSE_ERROR"
    NO_PDF_ROUTE = "NO_PDF_ROUTE"

    def classify(self, data: ClassificationInput) -> tuple[str, str]:
        if data.ocr_confidence is not None and data.ocr_confidence < data.ocr_threshold:
            return self.OCR_LOW_CONF, (
                f"OCR confidence {data.ocr_confidence:.2f} thấp hơn ngưỡng {data.ocr_threshold:.2f}."
            )
        if data.ambiguous:
            return self.REVIEW, "Có nhiều bản ghi cùng khóa; cần xác nhận thủ công."
        if data.fuzzy_suggestion_found:
            return self.REVIEW, "Chỉ có ứng viên fuzzy; không tự động xác nhận khớp."
        if data.unstructured_ocr_evidence:
            return self.REVIEW, "Tên được tìm thấy trong text OCR nhưng chưa xác định được hàng/cột của bảng."
        if not data.exact_key_found:
            return self.MISSING_IN_PDF, "Không tìm thấy khóa chính xác trong các bản ghi PDF đã trích xuất."
        if data.missing_pdf_value:
            return self.REVIEW, "Thiếu giá trị PDF ở trường được yêu cầu đối chiếu."
        if data.values_equal:
            return self.MATCH, "Các trường được ánh xạ khớp theo quy tắc chuẩn hóa hiện tại."
        return self.MISMATCH, "Có ít nhất một trường khác nhau sau chuẩn hóa."
