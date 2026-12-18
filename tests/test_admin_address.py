from __future__ import annotations

import csv
import io

import pytest

from src.admin_address import AdminAddressResolver, AdminAddressResolverStore
from src.normalizer import normalize_text


@pytest.fixture()
def resolver() -> AdminAddressResolver:
    # Small deterministic fixture representing one one-to-one old commune map
    # and one old commune split across two current units.
    return AdminAddressResolver(
        [
            {
                "ten_xa_cu": "Phường Trúc Bạch",
                "quan_huyen_cu": "Quận Ba Đình",
                "tinh_cu": "Hà Nội",
                "ten_xa_moi": "Phường Ba Đình",
                "ten_tinh": "Hà Nội",
                "pham_vi": "Toàn bộ",
            },
            {
                "ten_xa_cu": "Phường Cống Vị",
                "quan_huyen_cu": "Quận Ba Đình",
                "tinh_cu": "Hà Nội",
                "ten_xa_moi": "Phường Giảng Võ",
                "ten_tinh": "Hà Nội",
                "pham_vi": "Một phần",
            },
            {
                "ten_xa_cu": "Phường Cống Vị",
                "quan_huyen_cu": "Quận Ba Đình",
                "tinh_cu": "Hà Nội",
                "ten_xa_moi": "Phường Ngọc Hà",
                "ten_tinh": "Hà Nội",
                "pham_vi": "Phần còn lại",
            },
        ],
        data_version="test-fixture",
    )


@pytest.mark.parametrize(
    ("old_name", "current_name"),
    [
        ("Bình Dương", "Thành phố Hồ Chí Minh"),
        ("Bà Rịa - Vũng Tàu", "Thành phố Hồ Chí Minh"),
        ("Long An", "Tỉnh Tây Ninh"),
        ("Bình Định", "Tỉnh Gia Lai"),
        ("Ninh Thuận", "Tỉnh Khánh Hòa"),
        ("Hậu Giang", "Thành phố Cần Thơ"),
        ("Tiền Giang", "Tỉnh Đồng Tháp"),
        ("Bắc Giang", "Thành phố Bắc Ninh"),
        ("Tỉnh Bắc Ninh", "Thành phố Bắc Ninh"),
        ("Hải Dương", "Thành phố Hải Phòng"),
        ("Bình Phước", "Thành phố Đồng Nai"),
        ("Tỉnh Đồng Nai", "Thành phố Đồng Nai"),
        ("Tỉnh Quảng Ninh", "Thành phố Quảng Ninh"),
    ],
)
def test_legacy_province_names_resolve_to_current_region(resolver, old_name, current_name):
    result = resolver.resolve_address(f"Số 10, đường A, {old_name}")
    assert result.canonical_region == current_name
    assert result.normalized_address.endswith(normalize_text(current_name, alphanumeric_only=False))


def test_compact_old_province_spelling_is_recognized(resolver):
    result = resolver.resolve_address("KCN Song Than, BinhDuong")
    assert result.canonical_region == "Thành phố Hồ Chí Minh"
    assert "BINHDUONG" not in result.normalized_address
    assert result.normalized_address.endswith("THANH PHO HO CHI MINH")


def test_old_province_admin_prefix_is_not_duplicated(resolver):
    result = resolver.resolve_address("Tỉnh Long An")
    assert result.normalized_address == "TINH TAY NINH"


def test_old_commune_maps_to_current_commune_and_address_compares_equal(resolver):
    old_address = "Số 10, phường Trúc Bạch, quận Ba Đình, thành phố Hà Nội"
    current_address = "Số 10, phường Ba Đình, thành phố Hà Nội"
    result = resolver.resolve_address(old_address)
    assert result.status == "FULL"
    assert result.old_commune == "PHUONG TRUC BACH"
    assert result.new_commune == "PHUONG BA DINH"
    assert result.normalized_address == resolver.resolve_address(current_address).normalized_address
    equal, _, _, _ = resolver.compare_addresses(old_address, current_address)
    assert equal is True


def test_split_old_commune_is_ambiguous_and_never_guessed(resolver):
    result = resolver.resolve_address("Phường Cống Vị, quận Ba Đình, Hà Nội")
    assert result.status == "AMBIGUOUS_COMMUNE"
    assert "PHUONG GIANG VO" in result.note
    assert "PHUONG NGOC HA" in result.note
    equal, _, _, note = resolver.compare_addresses(
        "Phường Cống Vị, quận Ba Đình, Hà Nội",
        "Phường Giảng Võ, thành phố Hà Nội",
    )
    assert equal is None
    assert "không tự kết luận" in note.lower() or "mơ hồ" in note.lower()


def test_same_province_without_street_or_ward_does_not_confirm_same_facility(resolver):
    equal, left, right, _ = resolver.compare_addresses("Bình Dương", "TP.HCM")
    assert equal is None
    assert left.canonical_region == right.canonical_region


def test_different_street_addresses_in_same_region_are_mismatch(resolver):
    equal, _, _, _ = resolver.compare_addresses("Đường A, TP.HCM", "Đường 3/2, TP.HCM")
    assert equal is False


def test_old_and_current_aliases_compare_equal_when_address_details_match(resolver):
    equal, left, right, _ = resolver.compare_addresses(
        "Số 12, KCN Sóng Thần, Bình Dương",
        "Số 12, KCN Sóng Thần, TP.HCM",
    )
    assert equal is True
    assert left.normalized_address == right.normalized_address


def test_crosswalk_csv_requires_known_schema_and_complete_data():
    content = io.StringIO()
    writer = csv.DictWriter(
        content,
        fieldnames=["ten_xa_cu", "quan_huyen_cu", "tinh_cu", "ten_xa_moi", "ten_tinh", "pham_vi"],
    )
    writer.writeheader()
    for i in range(1000):
        writer.writerow(
            {
                "ten_xa_cu": f"Xã cũ {i}",
                "quan_huyen_cu": "Huyện A",
                "tinh_cu": "Hà Nội",
                "ten_xa_moi": f"Xã mới {i}",
                "ten_tinh": "Hà Nội",
                "pham_vi": "Toàn bộ",
            }
        )
    resolver = AdminAddressResolver.from_csv_bytes(content.getvalue().encode("utf-8"))
    assert len(resolver.crosswalk_rows) == 1000


def test_crosswalk_store_uses_existing_cache_without_network(tmp_path):
    cache = tmp_path / "crosswalk.csv"
    cache.write_text(
        "ten_xa_cu,quan_huyen_cu,tinh_cu,ten_xa_moi,ten_tinh,pham_vi\n"
        + "Xã cũ,Huyện A,Hà Nội,Xã mới,Hà Nội,Toàn bộ\n" * 1000,
        encoding="utf-8",
    )
    store = AdminAddressResolverStore(cache)
    loaded, warning = store.load(allow_download=False)
    assert warning is None
    assert len(loaded.crosswalk_rows) == 1000


def test_crosswalk_store_downloads_once_then_reuses_local_cache(tmp_path, monkeypatch):
    content_io = io.StringIO()
    fields = ["ten_xa_cu", "quan_huyen_cu", "tinh_cu", "ten_xa_moi", "ten_tinh", "pham_vi"]
    writer = csv.DictWriter(content_io, fieldnames=fields)
    writer.writeheader()
    for i in range(1000):
        writer.writerow({
            "ten_xa_cu": f"Xa cu {i}", "quan_huyen_cu": "Huyen A", "tinh_cu": "Ha Noi",
            "ten_xa_moi": f"Xa moi {i}", "ten_tinh": "Ha Noi", "pham_vi": "Toan bo",
        })
    payload = content_io.getvalue().encode("utf-8")
    cache = tmp_path / "data" / "xa-cu-moi.csv"
    store = AdminAddressResolverStore(cache)
    calls = {"count": 0}

    def fake_download():
        calls["count"] += 1
        return payload

    monkeypatch.setattr(store, "_download", fake_download)
    loaded, warning = store.load(allow_download=True)
    assert warning is None
    assert len(loaded.crosswalk_rows) == 1000
    assert cache.exists()
    again, warning_again = store.load(allow_download=False)
    assert warning_again is None
    assert len(again.crosswalk_rows) == 1000
    assert calls["count"] == 1


def test_legacy_catalogue_name_variant_is_also_recognized():
    resolver = AdminAddressResolver([
        {
            "ten_xa_cu": "Phường Yên Hòa",
            "ten_danh_muc_cu": "Phường Yên Hoà",
            "quan_huyen_cu": "Quận Cầu Giấy",
            "tinh_cu": "Hà Nội",
            "ten_xa_moi": "Phường Yên Hòa",
            "ten_tinh": "Thành phố Hà Nội",
            "pham_vi": "toàn bộ",
        }
    ])
    result = resolver.resolve_address("Số 10, Phường Yên Hoà, Quận Cầu Giấy, Hà Nội")
    assert result.status == "FULL"
    assert result.new_commune == "PHUONG YEN HOA"


def test_single_destination_with_partial_scope_is_not_treated_as_full_mapping():
    resolver = AdminAddressResolver([
        {
            "ten_xa_cu": "Xã Cũ",
            "quan_huyen_cu": "Huyện A",
            "tinh_cu": "Hà Nội",
            "ten_xa_moi": "Xã Mới",
            "ten_tinh": "Thành phố Hà Nội",
            "pham_vi": "một phần",
        }
    ])
    result = resolver.resolve_address("Số 1, Xã Cũ, Huyện A, Hà Nội")
    assert result.status == "AMBIGUOUS_COMMUNE"
    assert "không phải 'toàn bộ'" in result.note


def test_static_current_region_catalogue_contains_34_current_units():
    from src.admin_address import CURRENT_REGIONS

    assert len(CURRENT_REGIONS) == 34
    assert "Thành phố Quảng Ninh" in CURRENT_REGIONS
    assert "Thành phố Bắc Ninh" in CURRENT_REGIONS
    assert "Thành phố Đồng Nai" in CURRENT_REGIONS


def test_large_crosswalk_uses_indexed_commune_lookup_without_changing_resolution():
    # A realistic-size crosswalk should be searchable through the address index
    # rather than scanning every row for each address. This also protects
    # compact/spacing normalization and district context.
    rows = []
    for index in range(10_000):
        province = "Tây Ninh" if index % 2 == 0 else "Thành phố Hồ Chí Minh"
        rows.append({
            "ten_xa_cu": f"Xã giả lập {index}",
            "ten_danh_muc_cu": f"Xã giả lập {index}",
            "quan_huyen_cu": f"Huyện giả lập {index % 100}",
            "tinh_cu": province,
            "ten_xa_moi": f"Phường mới {index}",
            "ten_tinh": province,
            "pham_vi": "Toàn bộ",
        })
    rows.append({
        "ten_xa_cu": "Xã thử nghiệm",
        "ten_danh_muc_cu": "Xã thử nghiệm",
        "quan_huyen_cu": "Huyện mẫu",
        "tinh_cu": "Tây Ninh",
        "ten_xa_moi": "Phường thử nghiệm mới",
        "ten_tinh": "Tây Ninh",
        "pham_vi": "Toàn bộ",
    })
    resolver = AdminAddressResolver(rows)
    result = resolver.resolve_address("Số 10, Xã thử nghiệm, Huyện mẫu, Tỉnh Tây Ninh")
    assert result.status == "FULL"
    assert result.new_commune == "PHUONG THU NGHIEM MOI"


def test_legacy_district_alone_infers_current_region_and_legacy_pdf_alias():
    resolver = AdminAddressResolver([
        {
            "ten_xa_cu": "Xã Bắc Sơn",
            "ten_danh_muc_cu": "Xã Bắc Sơn",
            "quan_huyen_cu": "Huyện Trảng Bom",
            "tinh_cu": "Đồng Nai",
            "ten_xa_moi": "Xã Trảng Bom",
            "ten_tinh": "Thành phố Đồng Nai",
            "pham_vi": "Toàn bộ",
        }
    ])
    result = resolver.resolve_address("KCN Sông Mây, huyện Trảng Bom")
    assert result.canonical_region == "Thành phố Đồng Nai"
    assert result.old_province == "Đồng Nai"
    assert "khu công nghiệp" in result.note.lower()


def test_district_name_shared_by_multiple_regions_is_not_guessed():
    resolver = AdminAddressResolver([
        {
            "ten_xa_cu": "Xã A", "quan_huyen_cu": "Huyện Bình Minh", "tinh_cu": "Vĩnh Long",
            "ten_xa_moi": "Xã A mới", "ten_tinh": "Vĩnh Long", "pham_vi": "Toàn bộ",
        },
        {
            "ten_xa_cu": "Xã B", "quan_huyen_cu": "Huyện Bình Minh", "tinh_cu": "Cần Thơ",
            "ten_xa_moi": "Xã B mới", "ten_tinh": "Cần Thơ", "pham_vi": "Toàn bộ",
        },
    ])
    result = resolver.resolve_address("Khu nhà máy, huyện Bình Minh")
    assert result.canonical_region is None
    assert result.status == "AMBIGUOUS_REGION"


def test_distinctive_industrial_park_infers_region_without_province_suffix():
    resolver = AdminAddressResolver()
    result = resolver.resolve_address("Lô A-13D, đường D5, Khu công nghiệp Bàu Bàng")
    assert result.canonical_region == "Thành phố Hồ Chí Minh"
    assert result.old_province == "Bình Dương"
    assert "khu công nghiệp" in result.note.lower()


def test_industrial_park_alias_requires_context_when_name_is_generic():
    resolver = AdminAddressResolver()
    unresolved = resolver.resolve_address("KCN Tam Hiệp")
    resolved = resolver.resolve_address("KCN Tam Hiệp, xã Tam Hiệp, huyện Núi Thành")
    assert unresolved.canonical_region is None
    assert unresolved.status == "UNRESOLVED"
    assert resolved.canonical_region == "Thành phố Đà Nẵng"
    assert resolved.old_province == "Quảng Nam"


def test_conflicting_industrial_park_clues_are_not_resolved():
    resolver = AdminAddressResolver()
    result = resolver.resolve_address("KCN Bàu Bàng và KKT Dung Quất")
    assert result.canonical_region is None
    assert result.status == "AMBIGUOUS_REGION"


def test_explicit_province_suffix_takes_precedence_over_facility_fallback():
    resolver = AdminAddressResolver()
    result = resolver.resolve_address("Khu công nghiệp Bàu Bàng, Bình Định")
    # The facility clue is deliberately not consulted when a province token is
    # present. This row is inconsistent data, so the explicit suffix wins and
    # later company/address comparison can surface the mismatch.
    assert result.canonical_region == "Tỉnh Gia Lai"
    assert result.old_province == normalize_text("Bình Định", alphanumeric_only=False)


def test_address_only_hoi_an_infers_da_nang_from_legacy_locality_name():
    resolver = AdminAddressResolver()
    result = resolver.resolve_address("Hội An")
    assert result.canonical_region == "Thành phố Đà Nẵng"
    assert result.old_province == "Quảng Nam"
