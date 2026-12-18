from __future__ import annotations

import unicodedata


VALID_ROTATIONS = {0, 90, 180, 270}


def suggest_rotation_for_filename(file_name: str) -> int:
    """Return a sample-informed base rotation hint, never an enforced decision."""
    normalized = "".join(
        char
        for char in unicodedata.normalize("NFKD", file_name).casefold()
        if not unicodedata.combining(char)
    ).replace(" ", "")
    if "tayninh" in normalized:
        return 270
    if "cantho" in normalized:
        return 90
    return 0


def suggest_page_rotation_overrides(file_name: str) -> dict[int, int]:
    """Return sample-informed page rotations for known mixed-orientation PDFs.

    These are UI defaults based on the supplied sample files, not an OCR
    orientation detector. Callers should let users review or replace them.
    Page numbers are 1-based PDF page numbers.
    """
    normalized = "".join(
        char
        for char in unicodedata.normalize("NFKD", file_name).casefold()
        if not unicodedata.combining(char)
    ).replace(" ", "")
    if "cantho" in normalized:
        return {4: 270, 6: 270}
    return {}


def parse_page_rotation_overrides(value: str | None) -> dict[int, int]:
    """Parse `page:rotation;page:rotation` overrides with strict validation."""
    if not value or not value.strip():
        return {}

    result: dict[int, int] = {}
    for entry in value.replace(",", ";").split(";"):
        token = entry.strip()
        if not token:
            continue
        if ":" not in token:
            raise ValueError(f"Thiếu dấu ':' trong cấu hình xoay trang '{token}'.")
        page_text, rotation_text = (part.strip() for part in token.split(":", 1))
        try:
            page_number = int(page_text)
            rotation = int(rotation_text)
        except ValueError as exc:
            raise ValueError(f"Cấu hình xoay trang không phải số: '{token}'.") from exc
        if page_number < 1:
            raise ValueError("Số trang phải bắt đầu từ 1.")
        if rotation not in VALID_ROTATIONS:
            raise ValueError("Góc xoay chỉ nhận 0, 90, 180 hoặc 270 độ.")
        if page_number in result:
            raise ValueError(f"Trang {page_number} được khai báo góc xoay nhiều lần.")
        result[page_number] = rotation
    return result
