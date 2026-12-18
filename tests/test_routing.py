from __future__ import annotations

from types import SimpleNamespace

from src.routing import build_address_route_groups, detect_address_regions, detect_pdf_region


def _row(number: int, address: str):
    return SimpleNamespace(row_number=number, values={"Địa chỉ": address})


def test_city_address_routes_to_same_city_pdf():
    groups = build_address_route_groups(
        [_row(2, "Đường 3/2, TP.HCM"), _row(3, "Quận 1, Thành phố Hồ Chí Minh")],
        address_column="Địa chỉ",
        pdf_file_names=["TPHCM.pdf", "TâyNinh.pdf"],
    )
    assert len(groups) == 1
    assert groups[0].route_key.startswith("REGION:Thành phố Hồ Chí Minh|PDF:")
    assert groups[0].row_numbers == [2, 3]
    assert groups[0].suggested_pdf_names == ["TPHCM.pdf"]


def test_legacy_province_pdf_name_routes_to_consolidated_current_region():
    assert detect_pdf_region("BinhDuong.pdf") == "Thành phố Hồ Chí Minh"
    assert detect_address_regions("KCN Sóng Thần, Bình Dương", ["BinhDuong.pdf"]) == ["Thành phố Hồ Chí Minh"]
    groups = build_address_route_groups(
        [_row(2, "KCN Sóng Thần, Bình Dương")],
        address_column="Địa chỉ",
        pdf_file_names=["BinhDuong.pdf"],
    )
    assert groups[0].suggested_pdf_names == ["BinhDuong.pdf"]


def test_ambiguous_address_is_not_auto_routed():
    groups = build_address_route_groups(
        [_row(2, "TP.HCM và Tây Ninh")],
        address_column="Địa chỉ",
        pdf_file_names=["TPHCM.pdf", "TâyNinh.pdf"],
    )
    assert len(groups) == 1
    assert groups[0].ambiguous is True
    assert groups[0].region is None
    assert groups[0].suggested_pdf_names == []


def test_unrecognized_addresses_are_kept_as_separate_manual_groups():
    groups = build_address_route_groups(
        [_row(2, "Hội An"), _row(3, "Huế"), _row(4, "Hội An")],
        address_column="Địa chỉ",
        pdf_file_names=["TPHCM.pdf", "TâyNinh.pdf"],
    )
    assert len(groups) == 2
    assert sorted(group.row_count for group in groups) == [1, 2]
    assert all(group.suggested_pdf_names == [] for group in groups)


def test_pdf_filename_containing_multiple_regions_is_not_used_as_route_alias():
    assert detect_pdf_region("TPHCM_TayNinh.pdf") is None


def test_old_province_prefers_legacy_named_pdf_then_falls_back_to_current_pdf():
    legacy = build_address_route_groups(
        [_row(2, "KCN Sóng Thần, Bình Dương")],
        address_column="Địa chỉ",
        pdf_file_names=["TPHCM.pdf", "BinhDuong.pdf"],
    )
    current = build_address_route_groups(
        [_row(2, "KCN Sóng Thần, Bình Dương")],
        address_column="Địa chỉ",
        pdf_file_names=["TPHCM.pdf"],
    )
    assert legacy[0].region == "Thành phố Hồ Chí Minh"
    assert legacy[0].suggested_pdf_names == ["BinhDuong.pdf"]
    assert current[0].suggested_pdf_names == ["TPHCM.pdf"]


def test_pdf_filename_with_underscores_is_parsed_as_multiple_regions():
    assert detect_pdf_region("TPHCM_TayNinh.pdf") is None


def test_old_and_current_addresses_in_same_new_province_keep_distinct_pdf_routes():
    groups = build_address_route_groups(
        [
            _row(2, "KCN Sóng Thần, Bình Dương"),
            _row(3, "Đường 3/2, TP.HCM"),
        ],
        address_column="Địa chỉ",
        pdf_file_names=["TPHCM.pdf", "BinhDuong.pdf"],
    )
    assert len(groups) == 2
    by_row = {group.row_numbers[0]: group for group in groups}
    assert by_row[2].region == by_row[3].region == "Thành phố Hồ Chí Minh"
    assert by_row[2].suggested_pdf_names == ["BinhDuong.pdf"]
    assert by_row[3].suggested_pdf_names == ["TPHCM.pdf"]
    assert by_row[2].route_key != by_row[3].route_key


def test_2026_new_city_pdf_names_are_detected_as_current_regions():
    assert detect_pdf_region("QuangNinh.pdf") == "Thành phố Quảng Ninh"
    assert detect_pdf_region("BacNinh.pdf") == "Thành phố Bắc Ninh"
    assert detect_pdf_region("DongNai.pdf") == "Thành phố Đồng Nai"


def test_legacy_province_addresses_route_to_2026_city_pdf_names():
    cases = [
        ("Tỉnh Quảng Ninh", "QuangNinh.pdf", "Thành phố Quảng Ninh"),
        ("Tỉnh Bắc Ninh", "BacNinh.pdf", "Thành phố Bắc Ninh"),
        ("Tỉnh Đồng Nai", "DongNai.pdf", "Thành phố Đồng Nai"),
    ]
    for address, file_name, expected_region in cases:
        groups = build_address_route_groups(
            [_row(2, address)],
            address_column="Địa chỉ",
            pdf_file_names=[file_name],
        )
        assert groups[0].region == expected_region
        assert groups[0].suggested_pdf_names == [file_name]


def test_missing_province_uses_industrial_park_to_prefer_legacy_pdf():
    groups = build_address_route_groups(
        [_row(2, "Lô A-13D, Khu công nghiệp Bàu Bàng")],
        address_column="Địa chỉ",
        pdf_file_names=["TPHCM.pdf", "BinhDuong.pdf", "TayNinh.pdf"],
    )
    assert len(groups) == 1
    assert groups[0].region == "Thành phố Hồ Chí Minh"
    assert groups[0].suggested_pdf_names == ["BinhDuong.pdf"]
    assert groups[0].legacy_names == ["Bình Dương"]


def test_missing_province_uses_old_district_to_prefer_matching_legacy_pdf():
    from src.admin_address import AdminAddressResolver

    resolver = AdminAddressResolver([
        {
            "ten_xa_cu": "Xã Bắc Sơn", "quan_huyen_cu": "Huyện Trảng Bom", "tinh_cu": "Đồng Nai",
            "ten_xa_moi": "Xã Trảng Bom", "ten_tinh": "Thành phố Đồng Nai", "pham_vi": "Toàn bộ",
        }
    ])
    groups = build_address_route_groups(
        [_row(2, "KCN Sông Mây, huyện Trảng Bom")],
        address_column="Địa chỉ",
        pdf_file_names=["DongNai.pdf", "BinhPhuoc.pdf"],
        resolver=resolver,
    )
    assert groups[0].region == "Thành phố Đồng Nai"
    assert groups[0].suggested_pdf_names == ["DongNai.pdf"]
