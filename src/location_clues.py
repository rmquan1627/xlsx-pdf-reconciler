from __future__ import annotations

"""Curated high-specificity industrial/location clues for province routing.

This is intentionally a conservative fallback used only when an address does
not explicitly contain a province/city and commune/district crosswalk cannot
resolve it. It never overrides an explicit province token.
"""

from dataclasses import dataclass
import re
from typing import Iterable

from .normalizer import normalize_text


def _plain(value: object) -> str:
    text = "" if value is None else str(value)
    text = re.sub(r"[^\w]+", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text).strip()
    return normalize_text(text, alphanumeric_only=False)


def _contains(haystack: str, phrase: str) -> bool:
    return bool(phrase and f" {phrase} " in f" {haystack} ")


@dataclass(frozen=True)
class LocationClue:
    clue_id: str
    aliases: tuple[str, ...]
    canonical_region: str
    legacy_province: str | None = None
    require_any: tuple[str, ...] = ()
    source_url: str = ""


@dataclass(frozen=True)
class LocationInference:
    canonical_region: str | None
    legacy_province: str | None
    status: str
    evidence: tuple[str, ...]
    note: str


# Aliases are intentionally distinctive. Generic names such as "KCN Hòa Bình"
# require contextual tokens to avoid mapping a namesake industrial park.
LOCATION_CLUES: tuple[LocationClue, ...] = (
    LocationClue(
        "bau-bang", ("khu công nghiệp bàu bàng", "kcn bàu bàng", "bau bang industrial park"),
        "Thành phố Hồ Chí Minh", "Bình Dương",
        source_url="https://investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-bau-bang.html",
    ),
    LocationClue(
        "song-than-3", ("khu công nghiệp sóng thần 3", "kcn sóng thần 3", "song than 3"),
        "Thành phố Hồ Chí Minh", "Bình Dương",
    ),
    LocationClue(
        "protrade", ("khu công nghiệp quốc tế protrade", "kcn quốc tế protrade", "protrade international industrial park"),
        "Thành phố Hồ Chí Minh", "Bình Dương",
        source_url="https://investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-quoc-te-protrade-pitp.html",
    ),
    LocationClue(
        "thoi-hoa", ("khu công nghiệp thới hòa", "kcn thới hòa"),
        "Thành phố Hồ Chí Minh", "Bình Dương",
    ),
    LocationClue(
        "nam-tan-uyen", ("khu công nghiệp nam tân uyên", "kcn nam tân uyên", "nam tan uyen industrial park"),
        "Thành phố Hồ Chí Minh", "Bình Dương",
        source_url="https://investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-nam-tan-uyen.html",
    ),
    LocationClue(
        "phu-my-2-expanded", ("khu công nghiệp phú mỹ ii mở rộng", "kcn phú mỹ ii mở rộng", "kcn phú mỹ 2 mở rộng", "phu my 2 expanded industrial park"),
        "Thành phố Hồ Chí Minh", "Bà Rịa - Vũng Tàu",
        source_url="https://nso.com.vn/vi/n/detail/kcn-phu-my-2-mo-rong-185",
    ),
    LocationClue(
        "dong-xuyen", ("khu công nghiệp đông xuyên", "kcn đông xuyên", "dong xuyen industrial park"),
        "Thành phố Hồ Chí Minh", "Bà Rịa - Vũng Tàu",
        source_url="https://www.investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-dong-xuyen.html",
    ),
    LocationClue(
        "my-xuan-b1", ("kcn mỹ xuân b1 tiến hùng", "khu công nghiệp mỹ xuân b1 tiến hùng", "my xuan b1 tien hung"),
        "Thành phố Hồ Chí Minh", "Bà Rịa - Vũng Tàu",
    ),
    LocationClue(
        "phu-my-3", ("khu công nghiệp chuyên sâu phú mỹ 3", "kcn chuyên sâu phú mỹ 3", "kcn phú mỹ iii"),
        "Thành phố Hồ Chí Minh", "Bà Rịa - Vũng Tàu",
    ),
    LocationClue(
        "bau-xeo", ("khu công nghiệp bàu xéo", "kcn bàu xéo", "bau xeo industrial park"),
        "Thành phố Đồng Nai", "Đồng Nai",
        source_url="https://www.investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-bau-xeo.html",
    ),
    LocationClue(
        "song-may", ("khu công nghiệp sông mây", "kcn sông mây", "song may industrial park"),
        "Thành phố Đồng Nai", "Đồng Nai",
        source_url="https://www.investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-song-may.html",
    ),
    LocationClue(
        "long-thanh", ("khu công nghiệp long thành", "kcn long thành", "long thanh industrial park"),
        "Thành phố Đồng Nai", "Đồng Nai", require_any=("huyện long thành", "xã tam an", "đồng nai"),
    ),
    LocationClue(
        "tra-noc-2", ("khu công nghiệp trà nóc ii", "khu công nghiệp trà nóc 2", "kcn trà nóc ii", "kcn trà nóc 2", "tra noc 2 industrial park"),
        "Thành phố Cần Thơ", "Cần Thơ",
        source_url="https://investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-tra-noc-2.html",
    ),
    LocationClue(
        "tra-noc-1", ("khu công nghiệp trà nóc i", "khu công nghiệp trà nóc 1", "kcn trà nóc i", "kcn trà nóc 1"),
        "Thành phố Cần Thơ", "Cần Thơ",
        source_url="https://cipco.vn/ve-chung-toi/gioi-thieu-cipco/",
    ),
    LocationClue(
        "dung-quat", ("khu kinh tế dung quất", "kkt dung quất", "dung quat economic zone"),
        "Tỉnh Quảng Ngãi", "Quảng Ngãi",
        source_url="https://www.investvietnam.gov.vn/vi/kcn.pd/thong-tin-chung-ve-khu-kinh-te-dung-quat.html",
    ),
    LocationClue(
        "hoi-an", ("thành phố hội an", "thị xã hội an", "hội an", "hoi an"),
        "Thành phố Đà Nẵng", "Quảng Nam",
        source_url="https://investvietnam.gov.vn/vi/kcn.pd/kcn-tam-hiep.html",
    ),
    LocationClue(
        "chu-lai-economic-zone", ("khu kinh tế mở chu lai", "kkt mở chu lai", "chu lai open economic zone"),
        "Thành phố Đà Nẵng", "Quảng Nam",
        source_url="https://investvietnam.gov.vn/vi/kcn.pd/kcn-tam-hiep.html",
    ),
    LocationClue(
        "tam-hiep", ("khu công nghiệp tam hiệp", "kcn tam hiệp", "tam hiep industrial park"),
        "Thành phố Đà Nẵng", "Quảng Nam", require_any=("núi thành", "quảng nam", "chu lai"),
        source_url="https://investvietnam.gov.vn/vi/kcn.pd/kcn-tam-hiep.html",
    ),
    LocationClue(
        "tan-duc", ("khu công nghiệp tân đức", "kcn tân đức", "tan duc industrial park"),
        "Tỉnh Tây Ninh", "Long An", require_any=("đức hòa", "hựu thạnh", "hữu thạnh"),
        source_url="https://investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-tan-duc.html",
    ),
    LocationClue(
        "hai-son", ("khu công nghiệp hải sơn", "kcn hải sơn", "hai son industrial park"),
        "Tỉnh Tây Ninh", "Long An", require_any=("đức hòa", "đức hòa hạ", "bến lức"),
    ),
    LocationClue(
        "hoa-binh-long-an", ("khu công nghiệp hòa bình", "kcn hòa bình", "hoa binh industrial zone"),
        "Tỉnh Tây Ninh", "Long An", require_any=("nhị thành", "thủ thừa", "long an"),
    ),
    LocationClue(
        "hiep-phuoc", ("khu công nghiệp hiệp phước", "kcn hiệp phước", "hiep phuoc industrial park"),
        "Thành phố Hồ Chí Minh", "Thành phố Hồ Chí Minh", require_any=("nhà bè", "hiệp phước"),
    ),
    LocationClue(
        "dong-nam", ("khu công nghiệp đông nam", "kcn đông nam", "dong nam industrial park"),
        "Thành phố Hồ Chí Minh", "Thành phố Hồ Chí Minh", require_any=("củ chi", "hòa phú"),
    ),
)


def infer_region_from_location_clues(address: object) -> LocationInference:
    """Infer a province from distinctive industrial/economic-zone names.

    This function is a fallback for address strings without an explicit
    province/city. Required context is enforced for generic park names.
    Multiple conflicting matches are returned as ambiguous.
    """
    text = _plain(address)
    if not text:
        return LocationInference(None, None, "UNRESOLVED", (), "Địa chỉ trống.")

    matches: list[tuple[LocationClue, str]] = []
    for clue in LOCATION_CLUES:
        if clue.require_any and not any(_contains(text, _plain(item)) for item in clue.require_any):
            continue
        aliases = sorted((_plain(alias) for alias in clue.aliases), key=len, reverse=True)
        found_alias = next((alias for alias in aliases if _contains(text, alias)), None)
        if found_alias:
            matches.append((clue, found_alias))

    if not matches:
        return LocationInference(None, None, "UNRESOLVED", (), "Không có tên khu công nghiệp/khu kinh tế đủ đặc trưng để suy luận địa bàn.")

    regions = {clue.canonical_region for clue, _ in matches}
    evidence = tuple(sorted({alias for _, alias in matches}, key=lambda item: (-len(item), item)))
    if len(regions) != 1:
        return LocationInference(
            None, None, "AMBIGUOUS", evidence,
            "Các cụm từ khu công nghiệp/khu kinh tế trong địa chỉ chỉ tới nhiều tỉnh/thành khác nhau.",
        )

    region = next(iter(regions))
    legacy_names = {clue.legacy_province for clue, _ in matches if clue.legacy_province}
    legacy = next(iter(legacy_names)) if len(legacy_names) == 1 else None
    detail = ", ".join(evidence)
    return LocationInference(
        region, legacy, "INFERRED", evidence,
        f"Suy luận địa bàn từ địa danh cơ sở/khu công nghiệp: {detail} → {region}.",
    )
