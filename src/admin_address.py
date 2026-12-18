from __future__ import annotations

import csv
import io
import os
import re
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from .normalizer import normalize_text
from .location_clues import infer_region_from_location_clues

# Old provincial-level units -> current province/city after the 2025 arrangement.
# Province routing is deterministic and remains available offline.
CURRENT_REGIONS: dict[str, tuple[str, ...]] = {
    "Thành phố Hà Nội": ("Hà Nội", "Hà Tây", "TP Hà Nội", "Hanoi"),
    "Tỉnh Cao Bằng": ("Cao Bằng",),
    "Tỉnh Tuyên Quang": ("Tuyên Quang", "Hà Giang"),
    "Tỉnh Điện Biên": ("Điện Biên",),
    "Tỉnh Lai Châu": ("Lai Châu",),
    "Tỉnh Sơn La": ("Sơn La",),
    "Tỉnh Lào Cai": ("Lào Cai", "Yên Bái"),
    "Tỉnh Thái Nguyên": ("Thái Nguyên", "Bắc Kạn"),
    "Tỉnh Lạng Sơn": ("Lạng Sơn",),
    "Thành phố Quảng Ninh": ("Quảng Ninh", "Tỉnh Quảng Ninh"),
    "Thành phố Bắc Ninh": ("Bắc Ninh", "Tỉnh Bắc Ninh", "Bắc Giang"),
    "Tỉnh Phú Thọ": ("Phú Thọ", "Vĩnh Phúc", "Hòa Bình"),
    "Thành phố Hải Phòng": ("Hải Phòng", "Hải Dương"),
    "Tỉnh Hưng Yên": ("Hưng Yên", "Thái Bình"),
    "Tỉnh Ninh Bình": ("Ninh Bình", "Hà Nam", "Nam Định"),
    "Tỉnh Thanh Hóa": ("Thanh Hóa",),
    "Tỉnh Nghệ An": ("Nghệ An",),
    "Tỉnh Hà Tĩnh": ("Hà Tĩnh",),
    "Tỉnh Quảng Trị": ("Quảng Trị", "Quảng Bình"),
    "Thành phố Huế": ("Huế", "Thừa Thiên Huế", "Thừa Thiên-Huế"),
    "Thành phố Đà Nẵng": ("Đà Nẵng", "Quảng Nam"),
    "Tỉnh Quảng Ngãi": ("Quảng Ngãi", "Kon Tum"),
    "Tỉnh Gia Lai": ("Gia Lai", "Bình Định"),
    "Tỉnh Khánh Hòa": ("Khánh Hòa", "Ninh Thuận"),
    "Tỉnh Đắk Lắk": ("Đắk Lắk", "Phú Yên", "Dak Lak", "Đắc Lắc"),
    "Tỉnh Lâm Đồng": ("Lâm Đồng", "Đắk Nông", "Bình Thuận"),
    "Thành phố Đồng Nai": ("Đồng Nai", "Tỉnh Đồng Nai", "Bình Phước"),
    "Thành phố Hồ Chí Minh": (
        "Hồ Chí Minh", "TP.HCM", "TPHCM", "Sài Gòn", "Bình Dương", "Bà Rịa - Vũng Tàu",
        "Bà Rịa Vũng Tàu", "Vũng Tàu", "BRVT",
    ),
    "Tỉnh Tây Ninh": ("Tây Ninh", "Long An"),
    "Tỉnh Đồng Tháp": ("Đồng Tháp", "Tiền Giang"),
    "Tỉnh Vĩnh Long": ("Vĩnh Long", "Bến Tre", "Trà Vinh"),
    "Tỉnh An Giang": ("An Giang", "Kiên Giang"),
    "Thành phố Cần Thơ": ("Cần Thơ", "Hậu Giang", "Sóc Trăng"),
    "Tỉnh Cà Mau": ("Cà Mau", "Bạc Liêu"),
}

# Known short forms are expanded before resolving province tokens.
PROVINCE_SHORT_FORMS: dict[str, str] = {
    "TP HCM": "Thành phố Hồ Chí Minh",
    "TPHCM": "Thành phố Hồ Chí Minh",
    "TP HO CHI MINH": "Thành phố Hồ Chí Minh",
    "TP CAN THO": "Thành phố Cần Thơ",
    "TP DA NANG": "Thành phố Đà Nẵng",
    "TP HAI PHONG": "Thành phố Hải Phòng",
}

CROSSWALK_URL = (
    "https://raw.githubusercontent.com/HuyChuong/vietnam-administrative-units/"
    "main/data/xa-cu-moi.csv"
)
CROSSWALK_VERSION = "2026-09-20"
CROSSWALK_LICENSE = "CC BY 4.0"
MAX_CROSSWALK_BYTES = 16 * 1024 * 1024


def _plain(value: Any) -> str:
    """Accent-insensitive text with token boundaries retained."""
    if value is None:
        return ""
    text = str(value).replace("\u00a0", " ").strip()
    # normalize_text strips accents and punctuation but removes boundaries;
    # restore boundaries first to avoid matching a place name inside a word.
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text).strip()
    return normalize_text(text, alphanumeric_only=False)


def _contains_phrase(haystack: str, needle: str) -> bool:
    """Match a place name with normal token boundaries or a merged token.

    Real-world address exports frequently write ``BinhDuong`` while the
    administrative catalogue uses ``Binh Duong``. For multi-word names we
    allow an exact merged-token match, but never a loose substring inside a
    longer word.
    """
    if not haystack or not needle:
        return False
    if f" {needle} " in f" {haystack} ":
        return True
    compact_needle = normalize_text(needle)
    if len(compact_needle) < 4:
        return False
    return any(normalize_text(token) == compact_needle for token in haystack.split())


def _replace_phrase(text: str, phrase: str, replacement: str) -> str:
    """Replace a normalized phrase, including a single merged address token."""
    if not text or not phrase:
        return text
    result = re.sub(rf"(?<!\w){re.escape(phrase)}(?!\w)", replacement, text)
    compact_phrase = normalize_text(phrase)
    if len(compact_phrase) >= 4:
        tokens = result.split()
        tokens = [replacement if normalize_text(token) == compact_phrase else token for token in tokens]
        result = " ".join(tokens)
    return re.sub(r"\s+", " ", result).strip()


def _region_alias_index() -> dict[str, str]:
    index: dict[str, str] = {}
    for current_name, aliases in CURRENT_REGIONS.items():
        canonical = _plain(current_name)
        index[canonical] = current_name
        for alias in aliases:
            token = _plain(alias)
            if token:
                previous = index.get(token)
                # Deliberately preserve ambiguity if an alias ever maps twice.
                if previous and previous != current_name:
                    index[token] = ""
                else:
                    index[token] = current_name
    for alias, current in PROVINCE_SHORT_FORMS.items():
        index[_plain(alias)] = current
    return index


REGION_ALIAS_INDEX = _region_alias_index()


@dataclass(frozen=True)
class AddressResolution:
    raw: str
    canonical_region: str | None
    normalized_address: str
    status: str
    note: str
    old_province: str | None = None
    old_commune: str | None = None
    new_commune: str | None = None
    old_district: str | None = None

    @property
    def is_ambiguous(self) -> bool:
        return self.status in {"AMBIGUOUS_REGION", "AMBIGUOUS_COMMUNE", "UNRESOLVED_COMMUNE"}


@dataclass(frozen=True)
class CommuneCrosswalkRow:
    old_commune: str
    old_catalog_name: str
    old_district: str
    old_province: str
    new_commune: str
    new_province: str
    scope: str


class AdminAddressResolver:
    """Offline-first resolver for old/new Vietnamese administrative addresses."""

    def __init__(self, rows: Iterable[dict[str, Any]] | None = None, *, data_version: str = "province-map-only") -> None:
        self.data_version = data_version
        self.crosswalk_rows: list[CommuneCrosswalkRow] = []
        self._old_index: dict[tuple[str, str, str], set[tuple[str, str]]] = {}
        self._old_by_name: dict[str, list[tuple[str, str, str, str]]] = {}
        self._old_scope_index: dict[tuple[str, str, str, str, str], set[str]] = {}
        self._new_by_name: dict[str, set[str]] = {}
        self._old_districts: dict[tuple[str, str], set[str]] = {}
        self._district_region_index: dict[str, set[str]] = {}
        self._district_legacy_index: dict[str, set[str]] = {}
        self._district_compact_index: dict[str, set[str]] = {}
        self._district_max_phrase_words = 1
        # Compact lookup indexes avoid scanning all 10k+ crosswalk aliases for
        # every Excel row. Keys are normalized names with whitespace removed.
        self._old_compact_index: dict[str, set[str]] = {}
        self._new_compact_index: dict[str, set[str]] = {}
        self._old_max_phrase_words = 1
        self._new_max_phrase_words = 1

        for raw in rows or []:
            row = CommuneCrosswalkRow(
                old_commune=str(raw.get("ten_xa_cu", "") or "").strip(),
                old_catalog_name=str(raw.get("ten_danh_muc_cu", "") or "").strip(),
                old_district=str(raw.get("quan_huyen_cu", "") or "").strip(),
                old_province=str(raw.get("tinh_cu", "") or "").strip(),
                new_commune=str(raw.get("ten_xa_moi", "") or "").strip(),
                new_province=str(raw.get("ten_tinh", "") or "").strip(),
                scope=str(raw.get("pham_vi", "") or "").strip(),
            )
            if not all((row.old_commune, row.old_province, row.new_commune, row.new_province)):
                continue
            self.crosswalk_rows.append(row)
            old_commune = _plain(row.old_commune)
            old_district = _plain(row.old_district)
            old_province = self.canonical_region(row.old_province) or _plain(row.old_province)
            new_commune = _plain(row.new_commune)
            new_province = self.canonical_region(row.new_province) or row.new_province
            self._old_index.setdefault((old_commune, old_district, old_province), set()).add((new_commune, new_province))
            old_name_aliases = {old_commune}
            if row.old_catalog_name:
                old_name_aliases.add(_plain(row.old_catalog_name))
            for old_name_alias in old_name_aliases:
                if not old_name_alias:
                    continue
                self._old_by_name.setdefault(old_name_alias, []).append((old_district, old_province, new_commune, new_province))
                scope_key = (old_name_alias, old_district, old_province, new_commune, new_province)
                self._old_scope_index.setdefault(scope_key, set()).add(_plain(row.scope))
            self._new_by_name.setdefault(new_commune, set()).add(new_province)
            if old_district:
                self._old_districts.setdefault((old_district, old_province), set()).add(old_commune)
                # Keep both the formal form (HUYEN TRANG BOM) and the short
                # form (TRANG BOM), so legacy addresses may omit "huyện".
                district_aliases = {old_district}
                stripped_district = re.sub(r"^(?:QUAN|HUYEN|THI XA)\s+", "", old_district).strip()
                if stripped_district:
                    district_aliases.add(stripped_district)
                for district_alias in district_aliases:
                    self._district_region_index.setdefault(district_alias, set()).add(old_province)
                    self._district_legacy_index.setdefault(district_alias, set()).add(row.old_province)

        for district_alias in self._district_region_index:
            self._district_compact_index.setdefault(district_alias.replace(" ", ""), set()).add(district_alias)
            self._district_max_phrase_words = max(self._district_max_phrase_words, len(district_alias.split()))

        for alias in self._old_by_name:
            self._old_compact_index.setdefault(alias.replace(" ", ""), set()).add(alias)
            self._old_max_phrase_words = max(self._old_max_phrase_words, len(alias.split()))
        for alias in self._new_by_name:
            self._new_compact_index.setdefault(alias.replace(" ", ""), set()).add(alias)
            self._new_max_phrase_words = max(self._new_max_phrase_words, len(alias.split()))

    @classmethod
    def from_csv_bytes(cls, content: bytes, *, data_version: str = CROSSWALK_VERSION) -> "AdminAddressResolver":
        if len(content) > MAX_CROSSWALK_BYTES:
            raise ValueError("Bảng đối chiếu địa giới vượt giới hạn kích thước cho phép.")
        text = content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        required = {"ten_xa_cu", "quan_huyen_cu", "tinh_cu", "ten_xa_moi", "ten_tinh", "pham_vi"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("Bảng đối chiếu địa giới không đúng cấu trúc dữ liệu dự kiến.")
        rows = list(reader)
        if len(rows) < 1000:
            raise ValueError("Bảng đối chiếu địa giới không đầy đủ (ít hơn 1.000 dòng).")
        return cls(rows, data_version=data_version)

    @classmethod
    def from_csv_path(cls, path: str | Path, *, data_version: str = CROSSWALK_VERSION) -> "AdminAddressResolver":
        return cls.from_csv_bytes(Path(path).read_bytes(), data_version=data_version)

    def canonical_region(self, value: Any) -> str | None:
        token = _plain(value)
        if not token:
            return None
        # Exact region or alias first.
        exact = REGION_ALIAS_INDEX.get(token)
        if exact:
            return exact
        # Dataset may use formal labels such as "Thành phố ...".
        matches = self.find_regions(str(value))
        return matches[0] if len(matches) == 1 else None

    def matching_region_aliases(self, address: Any, region: str | None = None) -> list[str]:
        """Return normalized province aliases found in an address.

        Exposed for file routing: an old-province PDF (e.g. BinhDuong.pdf) is
        preferred when the raw address explicitly names that old province;
        otherwise the app falls back to the current consolidated-region PDF.
        """
        text = _plain(address)
        found = [
            alias for alias, canonical in REGION_ALIAS_INDEX.items()
            if canonical and (region is None or canonical == region) and _contains_phrase(text, alias)
        ]
        return sorted(set(found), key=lambda item: (-len(item), item))

    def find_regions(self, address: Any) -> list[str]:
        found = {
            REGION_ALIAS_INDEX[alias]
            for alias in self.matching_region_aliases(address)
            if REGION_ALIAS_INDEX.get(alias)
        }
        return sorted(found)

    @staticmethod
    def _matched_catalog_names(
        address_text: str,
        known_names: dict[str, Any],
        compact_index: dict[str, set[str]],
        max_phrase_words: int,
    ) -> set[str]:
        """Find known commune names by address n-grams in near-linear time.

        The previous implementation iterated every catalogue alias for every
        Excel address (roughly 10k aliases × 200 rows), repeatedly normalizing
        every token. Building short contiguous n-grams from the address and
        looking them up in dictionaries makes work proportional to address
        length instead of catalogue size.
        """
        tokens = address_text.split()
        if not tokens:
            return set()
        matched: set[str] = set()
        max_words = min(max_phrase_words, len(tokens))
        for start in range(len(tokens)):
            compact_parts: list[str] = []
            for end in range(start, min(len(tokens), start + max_words)):
                token = tokens[end]
                compact_parts.append(token)
                phrase = " ".join(tokens[start : end + 1])
                if phrase in known_names:
                    matched.add(phrase)
                # Also recognize compact spellings such as "BinhDuong".
                compact = "".join(compact_parts)
                compact_matches = compact_index.get(compact)
                if compact_matches:
                    matched.update(compact_matches)
        return matched

    def _find_commune_candidates(self, address_text: str, region: str | None) -> list[tuple[str, str, str, str]]:
        matches: list[tuple[str, str, str, str]] = []
        candidate_names = self._matched_catalog_names(
            address_text,
            self._old_by_name,
            self._old_compact_index,
            self._old_max_phrase_words,
        )
        for old_name in candidate_names:
            entries = self._old_by_name[old_name]
            regional = [item for item in entries if item[1] == region] if region else entries
            if not regional:
                continue
            # When the old district appears, prefer the more specific records.
            district_matches = [item for item in regional if item[0] and _contains_phrase(address_text, item[0])]
            if district_matches:
                regional = district_matches
            unique = set(regional)
            matches.extend((old_name, *item) for item in unique)
        return matches

    def _find_old_district_names(self, address_text: str) -> set[str]:
        return self._matched_catalog_names(
            address_text,
            self._district_region_index,
            self._district_compact_index,
            self._district_max_phrase_words,
        )

    def _find_current_communes(self, address_text: str, region: str | None) -> list[str]:
        candidate_names = self._matched_catalog_names(
            address_text,
            self._new_by_name,
            self._new_compact_index,
            self._new_max_phrase_words,
        )
        return [
            commune for commune in candidate_names
            if region is None or region in self._new_by_name.get(commune, set())
        ]

    def resolve_address(self, value: Any) -> AddressResolution:
        raw = "" if value is None else str(value).strip()
        text = _plain(raw)
        if not text:
            return AddressResolution(raw, None, "", "UNRESOLVED", "Địa chỉ trống.")

        regions = self.find_regions(raw)
        if len(regions) > 1:
            return AddressResolution(
                raw, None, text, "AMBIGUOUS_REGION",
                "Địa chỉ chứa nhiều tỉnh/thành hiện hành khác nhau; không tự chọn một địa bàn.",
            )
        region = regions[0] if regions else None
        inference_note = ""
        inferred_legacy_province: str | None = None

        old_matches = self._find_commune_candidates(text, region)
        current_communes = self._find_current_communes(text, region)
        district_names = self._find_old_district_names(text)
        inferred_regions: set[str] = set()
        for _, _, _, _, new_region in old_matches:
            inferred_regions.add(new_region)
        for commune in current_communes:
            inferred_regions.update(self._new_by_name.get(commune, set()))
        district_regions = {
            candidate_region
            for district_name in district_names
            for candidate_region in self._district_region_index.get(district_name, set())
        }
        inferred_regions.update(district_regions)

        facility_inference = None
        if region is None:
            # Industrial/economic-zone aliases are a strict fallback only when
            # no province/city suffix was explicitly present. They may reinforce
            # commune/district evidence, but conflicting evidence remains REVIEW.
            facility_inference = infer_region_from_location_clues(raw)
            if facility_inference.status == "INFERRED" and facility_inference.canonical_region:
                inferred_regions.add(facility_inference.canonical_region)
            elif facility_inference.status == "AMBIGUOUS":
                return AddressResolution(raw, None, text, "AMBIGUOUS_REGION", facility_inference.note)

            if len(inferred_regions) == 1:
                region = next(iter(inferred_regions))
                if facility_inference and facility_inference.canonical_region == region:
                    inference_note = facility_inference.note
                    inferred_legacy_province = facility_inference.legacy_province
                elif district_regions == {region}:
                    inference_note = (
                        "Suy luận tỉnh/thành từ quận/huyện cũ trong địa chỉ: "
                        + ", ".join(sorted(district_names)) + f" → {region}."
                    )
                    legacy_values = {
                        legacy
                        for district_name in district_names
                        for legacy in self._district_legacy_index.get(district_name, set())
                    }
                    if len(legacy_values) == 1:
                        inferred_legacy_province = next(iter(legacy_values))
                elif old_matches or current_communes:
                    inference_note = f"Suy luận tỉnh/thành từ đơn vị xã/phường nhận diện duy nhất → {region}."
            elif len(inferred_regions) > 1:
                return AddressResolution(
                    raw, None, text, "AMBIGUOUS_REGION",
                    "Các bằng chứng xã/phường, quận/huyện hoặc khu công nghiệp chỉ tới nhiều tỉnh/thành; không tự chọn một địa bàn.",
                )

            if region is not None:
                # Once a district/facility clue establishes the province, repeat
                # commune lookup scoped to that region. This avoids carrying
                # same-named wards from unrelated provinces into the result.
                old_matches = self._find_commune_candidates(text, region)
                current_communes = self._find_current_communes(text, region)

        if region is None:
            return AddressResolution(
                raw, None, text, "UNRESOLVED",
                "Không tìm thấy tỉnh/thành, xã/phường, quận/huyện hoặc khu công nghiệp đủ đặc trưng để xác định địa bàn.",
            )

        canonical_text = text
        region_aliases = self.matching_region_aliases(raw, region)
        canonical_region_token = _plain(region)
        # Collapse every old/current spelling of the same province to one
        # canonical token, including compact forms such as ``BinhDuong``.
        old_provinces = [
            alias for alias in region_aliases
            if alias != canonical_region_token and alias not in {_plain(region.replace("Tỉnh ", "").replace("Thành phố ", ""))}
        ]
        old_province = max(old_provinces, key=len) if old_provinces else inferred_legacy_province
        for alias in region_aliases:
            # Remove a preceding administrative type label with the alias
            # (e.g. ``Tỉnh Long An``) before appending the current formal name.
            prefixed_pattern = rf"(?<!\w)(?:TINH|THANH PHO|TP)\s+{re.escape(alias)}(?!\w)"
            canonical_text = re.sub(prefixed_pattern, " ", canonical_text)
            canonical_text = _replace_phrase(canonical_text, alias, " ")
        canonical_text = re.sub(r"\s+", " ", canonical_text).strip()
        if canonical_region_token not in canonical_text.split():
            canonical_text = f"{canonical_text} {canonical_region_token}".strip()

        # If a legacy commune maps to exactly one current commune in the given
        # province (and district context when present), rewrite it. If it was
        # split across several new communes, do not guess from its old name.
        matched_old_communes = list(dict.fromkeys(item[0] for item in old_matches))
        if len(matched_old_communes) == 1:
            old_commune = matched_old_communes[0]
            rows_for_commune = [item for item in old_matches if item[0] == old_commune]
            destinations = {(item[3], item[4]) for item in rows_for_commune}
            new_commune, _ = next(iter(destinations)) if len(destinations) == 1 else (None, None)
            scopes: set[str] = set()
            for item in rows_for_commune:
                scope_key = (old_commune, item[1], item[2], item[3], item[4])
                scopes.update(self._old_scope_index.get(scope_key, set()))
            # A single destination is not sufficient when the source says that
            # only part/remainder of the old commune belongs there.
            maps_whole_commune = bool(scopes) and scopes == {"TOAN BO"}
            if len(destinations) == 1 and maps_whole_commune:
                canonical_text = _replace_phrase(canonical_text, old_commune, new_commune)
                old_districts = [item[1] for item in rows_for_commune if item[1] and _contains_phrase(text, item[1])]
                for district in sorted(set(old_districts), key=len, reverse=True):
                    canonical_text = _replace_phrase(canonical_text, district, " ")
                canonical_text = re.sub(r"\s+", " ", canonical_text).strip()
                return AddressResolution(
                    raw, region, canonical_text, "FULL",
                    f"Đã quy đổi {old_commune} → {new_commune}; địa bàn cấp tỉnh → {region}. " + inference_note,
                    old_province=old_province,
                    old_commune=old_commune,
                    new_commune=new_commune,
                    old_district=old_districts[0] if old_districts else None,
                )
            new_names = sorted({item[0] for item in destinations})
            if len(destinations) > 1:
                detail = f"liên quan nhiều đơn vị mới ({', '.join(new_names)})"
            else:
                detail = f"có phạm vi ánh xạ không phải 'toàn bộ' ({', '.join(sorted(scopes)) or 'không rõ'})"
            return AddressResolution(
                raw, region, canonical_text, "AMBIGUOUS_COMMUNE",
                f"Đơn vị cũ {old_commune} {detail}; cần thông tin địa chỉ chi tiết hơn để phân biệt. " + inference_note,
                old_province=old_province,
                old_commune=old_commune,
            )

        if len(matched_old_communes) > 1:
            return AddressResolution(
                raw, region, canonical_text, "AMBIGUOUS_COMMUNE",
                "Địa chỉ chứa nhiều tên xã/phường cũ; không thể xác định đơn vị cần chuyển đổi. " + inference_note,
                old_province=old_province,
            )

        matched_current = sorted(set(current_communes))
        if len(matched_current) == 1:
            return AddressResolution(
                raw, region, canonical_text, "FULL",
                f"Địa chỉ đã dùng đơn vị cấp xã hiện hành; địa bàn cấp tỉnh: {region}.",
                old_province=old_province,
                new_commune=matched_current[0],
            )
        if len(matched_current) > 1:
            return AddressResolution(
                raw, region, canonical_text, "AMBIGUOUS_COMMUNE",
                "Địa chỉ khớp nhiều tên xã/phường; không tự chọn. " + inference_note,
                old_province=old_province,
            )

        return AddressResolution(
            raw, region, canonical_text, "PROVINCE_ONLY",
            f"Đã xác định địa bàn cấp tỉnh → {region}; chưa đủ dữ liệu để chuẩn hóa xã/phường cũ. " + inference_note,
            old_province=old_province,
        )

    def compare_addresses(self, left: Any, right: Any) -> tuple[bool | None, AddressResolution, AddressResolution, str]:
        left_result = self.resolve_address(left)
        right_result = self.resolve_address(right)
        if not left_result.normalized_address or not right_result.normalized_address:
            return None, left_result, right_result, "Thiếu địa chỉ ở một trong hai nguồn."
        if left_result.normalized_address == right_result.normalized_address:
            canonical_tokens = {_plain(left_result.canonical_region), _plain(right_result.canonical_region)} - {""}
            residual = left_result.normalized_address
            for token in sorted(canonical_tokens, key=len, reverse=True):
                residual = _replace_phrase(residual, token, " ")
            residual = re.sub(r"\s+", " ", residual).strip()
            if not residual:
                return None, left_result, right_result, (
                    "Hai nguồn chỉ xác định cùng tỉnh/thành, chưa có số nhà/đường/xã/phường "
                    "để xác minh đúng cơ sở."
                )
            notes = "; ".join(dict.fromkeys(
                item.note for item in (left_result, right_result) if item.note
            ))
            return True, left_result, right_result, notes or "Địa chỉ khớp sau chuẩn hóa địa giới."
        left_ambiguous = left_result.is_ambiguous or left_result.status == "UNRESOLVED"
        right_ambiguous = right_result.is_ambiguous or right_result.status == "UNRESOLVED"
        if left_ambiguous or right_ambiguous:
            return None, left_result, right_result, (
                "Địa chỉ có đơn vị hành chính chưa thể quy đổi duy nhất; không tự kết luận lệch. "
                + left_result.note + " " + right_result.note
            )

        if left_result.canonical_region and left_result.canonical_region == right_result.canonical_region:
            # If the ward/district conversion is unavailable, do not call an
            # administrative-name difference a mismatch. Street/house-level
            # differences without unresolved administrative markers are still
            # meaningful evidence that the two addresses differ.
            administrative_markers = {"PHUONG", "XA", "QUAN", "HUYEN", "THI TRAN", "THANH PHO", "THI XA"}
            def has_unresolved_admin_marker(result: AddressResolution) -> bool:
                text = result.normalized_address
                region_token = _plain(result.canonical_region)
                text = _replace_phrase(text, region_token, " ")
                tokens = set(text.split())
                return bool(tokens & administrative_markers)

            if (
                left_result.status == "PROVINCE_ONLY" or right_result.status == "PROVINCE_ONLY"
            ) and (has_unresolved_admin_marker(left_result) or has_unresolved_admin_marker(right_result)):
                return None, left_result, right_result, (
                    "Địa chỉ khác nhau nhưng còn thành phần xã/phường/quận/huyện chưa có đủ dữ liệu "
                    "để quy đổi; cần kiểm tra thay vì kết luận sai địa chỉ."
                )

        if left_result.status == "UNRESOLVED" or right_result.status == "UNRESOLVED":
            return None, left_result, right_result, "Chưa xác định đủ địa giới để kết luận địa chỉ."
        return False, left_result, right_result, "Địa chỉ khác sau khi chuẩn hóa đơn vị hành chính cũ/mới."


class AdminAddressResolverStore:
    """Load a public crosswalk once and cache locally. No user documents are sent."""

    def __init__(self, cache_path: str | Path | None = None, *, timeout_seconds: float = 20.0) -> None:
        self.cache_path = Path(cache_path or Path("data") / "admin_crosswalk" / "xa-cu-moi.csv")
        self.timeout_seconds = timeout_seconds

    def load(self, *, allow_download: bool = True) -> tuple[AdminAddressResolver, str | None]:
        if self.cache_path.exists():
            try:
                return AdminAddressResolver.from_csv_path(self.cache_path), None
            except Exception:
                # A corrupt/stale cache is replaced atomically if network is available.
                pass
        if allow_download:
            try:
                content = self._download()
                resolver = AdminAddressResolver.from_csv_bytes(content)
                self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                fd, temp_name = tempfile.mkstemp(prefix="admin-crosswalk-", suffix=".csv", dir=self.cache_path.parent)
                try:
                    with os.fdopen(fd, "wb") as stream:
                        stream.write(content)
                    os.replace(temp_name, self.cache_path)
                finally:
                    if os.path.exists(temp_name):
                        os.unlink(temp_name)
                return resolver, None
            except Exception as exc:
                return AdminAddressResolver(), f"Không tải được bảng địa giới công khai ({type(exc).__name__}: {exc}). Đang dùng ánh xạ tỉnh/thành offline; chuyển đổi xã/phường cũ sang mới có thể cần kiểm tra."
        return AdminAddressResolver(), "Chưa có cache xã/phường cũ → mới; đang dùng ánh xạ tỉnh/thành offline."

    def _download(self) -> bytes:
        request = urllib.request.Request(
            CROSSWALK_URL,
            headers={"User-Agent": "XLSX-PDF-Reconciler/1.0", "Accept": "text/csv"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > MAX_CROSSWALK_BYTES:
                raise ValueError("Bảng địa giới công khai vượt giới hạn kích thước.")
            content = response.read(MAX_CROSSWALK_BYTES + 1)
        if len(content) > MAX_CROSSWALK_BYTES:
            raise ValueError("Bảng địa giới công khai vượt giới hạn kích thước.")
        return content
