from decimal import Decimal

from src.normalizer import normalize_date, normalize_number, normalize_text


def test_normalize_vietnamese_company_name():
    assert normalize_text("  Công ty TNHH  Ánh Dương  ") == "CONGTYTNHHANHDUONG"


def test_normalize_number_with_explicit_vietnamese_separators():
    assert normalize_number("1.234,56", decimal_separator=",", thousands_separator=".") == Decimal("1234.56")


def test_ambiguous_number_is_not_guessed():
    assert normalize_number("1,2345") is None


def test_date_requires_configured_format_for_ambiguous_values():
    assert normalize_date("14/12/2026") is None
    assert normalize_date("14/12/2026", formats=["%d/%m/%Y"]).isoformat() == "2026-12-14"
