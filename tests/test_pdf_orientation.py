import pytest

from src.pdf_orientation import (
    parse_page_rotation_overrides,
    suggest_page_rotation_overrides,
    suggest_rotation_for_filename,
)


def test_sample_rotation_hints_are_filename_based_and_non_mandatory():
    assert suggest_rotation_for_filename("TâyNinh.pdf") == 270
    assert suggest_rotation_for_filename("CầnThơ.pdf") == 90
    assert suggest_rotation_for_filename("some_other.pdf") == 0


def test_sample_page_rotation_overrides_are_one_based_and_sample_specific():
    assert suggest_page_rotation_overrides("CầnThơ.pdf") == {4: 270, 6: 270}
    assert suggest_page_rotation_overrides("Can Tho.pdf") == {4: 270, 6: 270}
    assert suggest_page_rotation_overrides("TâyNinh.pdf") == {}
    assert suggest_page_rotation_overrides("another_scan.pdf") == {}


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("", {}),
        ("4:270;6:90", {4: 270, 6: 90}),
        ("4:270, 6:90", {4: 270, 6: 90}),
    ],
)
def test_parse_page_rotation_overrides(value, expected):
    assert parse_page_rotation_overrides(value) == expected


@pytest.mark.parametrize("value", ["0:90", "2:45", "page:180", "3:90;3:270", "3-90"])
def test_parse_page_rotation_overrides_rejects_invalid_entries(value):
    with pytest.raises(ValueError):
        parse_page_rotation_overrides(value)
