from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable


def _strip_accents(text: str) -> str:
    text = text.replace("Đ", "D").replace("đ", "d")
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_text(value: Any, *, remove_accents: bool = True, alphanumeric_only: bool = True) -> str:
    """Normalize text for deterministic matching; never changes the raw source value."""
    if value is None:
        return ""
    text = str(value).replace("\u00a0", " ").strip()
    text = re.sub(r"\s+", " ", text)
    if remove_accents:
        text = _strip_accents(text)
    text = text.upper()
    if alphanumeric_only:
        text = "".join(ch for ch in text if ch.isalnum())
    return text


def normalize_number(
    value: Any,
    *,
    decimal_separator: str | None = None,
    thousands_separator: str | None = None,
) -> Decimal | None:
    """Parse a number only with explicit locale settings or an unambiguous format."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, bool):
        return Decimal(int(value))
    if isinstance(value, (int, float, Decimal)):
        try:
            return Decimal(str(value))
        except InvalidOperation:
            return None

    text = str(value).strip().replace("\u00a0", "").replace(" ", "")
    text = re.sub(r"[^0-9,\.\-+]", "", text)
    if not text or text in {"-", "+", ",", "."}:
        return None

    if decimal_separator:
        if thousands_separator:
            text = text.replace(thousands_separator, "")
        if decimal_separator != ".":
            text = text.replace(decimal_separator, ".")
    else:
        # A mixed comma/dot value is interpreted by its right-most separator.
        if "," in text and "." in text:
            decimal = "," if text.rfind(",") > text.rfind(".") else "."
            thousands = "." if decimal == "," else ","
            text = text.replace(thousands, "").replace(decimal, ".")
        elif "," in text or "." in text:
            sep = "," if "," in text else "."
            pieces = text.split(sep)
            if len(pieces) == 2 and len(pieces[1]) in (1, 2):
                text = pieces[0] + "." + pieces[1]
            elif all(len(p) == 3 for p in pieces[1:]):
                text = "".join(pieces)
            else:
                # Ambiguous; require explicit locale instead of guessing.
                return None

    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def normalize_date(value: Any, *, formats: Iterable[str] | None = None) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, (int, float)):
        # Excel serial dates are deliberately not guessed here.
        return None
    text = str(value).strip()
    candidates = list(formats or ("%Y-%m-%d", "%Y/%m/%d"))
    for fmt in candidates:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def normalize_value(value: Any, value_type: str = "text", **options: Any) -> Any:
    if value_type == "number":
        return normalize_number(value, **options)
    if value_type == "date":
        return normalize_date(value, **options)
    if value_type == "text":
        return normalize_text(value, **options)
    raise ValueError(f"Unsupported value_type: {value_type}")
