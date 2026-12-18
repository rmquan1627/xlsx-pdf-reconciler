from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
from typing import Any

from .admin_address import AdminAddressResolver
from .normalizer import normalize_text


@dataclass
class AddressRouteGroup:
    route_key: str
    label: str
    region: str | None
    row_numbers: list[int] = field(default_factory=list)
    address_examples: list[str] = field(default_factory=list)
    suggested_pdf_names: list[str] = field(default_factory=list)
    ambiguous: bool = False
    resolution_notes: list[str] = field(default_factory=list)
    legacy_names: list[str] = field(default_factory=list)

    @property
    def row_count(self) -> int:
        return len(self.row_numbers)


def pdf_region_identity(
    file_name: str,
    resolver: AdminAddressResolver | None = None,
) -> tuple[str, tuple[str, ...]] | None:
    """Map a current or legacy province PDF filename to the current region."""
    resolver = resolver or AdminAddressResolver()
    stem = Path(file_name).stem
    searchable_stem = stem.replace("_", " ").replace("-", " ")
    regions = resolver.find_regions(searchable_stem)
    if len(regions) == 1:
        return regions[0], (normalize_text(stem),)
    if len(regions) > 1:
        return None

    # An unknown, simple filename can still be used as a literal alias, but
    # return a stable normalized key rather than its original casing.
    normalized = normalize_text(stem)
    words = [part for part in stem.replace("_", " ").replace("-", " ").split() if part]
    if 1 <= len(words) <= 3 and len(normalized) >= 4 and not any(ch.isdigit() for ch in normalized):
        return normalized, (normalized,)
    return None


def detect_pdf_region(file_name: str, resolver: AdminAddressResolver | None = None) -> str | None:
    identity = pdf_region_identity(file_name, resolver)
    return identity[0] if identity else None


def detect_address_regions(
    address: Any,
    pdf_file_names: list[str] | None = None,
    resolver: AdminAddressResolver | None = None,
) -> list[str]:
    resolver = resolver or AdminAddressResolver()
    regions = set(resolver.find_regions(address))
    # If the locality itself identifies a unique current region, the resolver
    # may infer the route even when the address omitted the province name.
    if not regions and address:
        resolved = resolver.resolve_address(address)
        if resolved.canonical_region:
            regions.add(resolved.canonical_region)
    return sorted(regions)


def _filename_matches_alias(file_name: str, alias: str) -> bool:
    stem = normalize_text(Path(file_name).stem)
    token = normalize_text(alias)
    return bool(token and len(token) >= 4 and token in stem)


def build_address_route_groups(
    excel_rows: list[Any],
    *,
    address_column: str,
    pdf_file_names: list[str],
    resolver: AdminAddressResolver | None = None,
) -> list[AddressRouteGroup]:
    """Automatically group legacy/current addresses and choose matching PDFs.

    If an address explicitly names an old province and a correspondingly named
    legacy PDF is supplied, prefer that exact locality file. Otherwise route
    to the PDF(s) named for the consolidated current province.
    """
    resolver = resolver or AdminAddressResolver()
    pdf_by_region: dict[str, list[str]] = {}
    pdf_identities: dict[str, str | None] = {}
    for file_name in pdf_file_names:
        region = detect_pdf_region(file_name, resolver)
        pdf_identities[file_name] = region
        if region:
            pdf_by_region.setdefault(region, []).append(file_name)

    groups: dict[str, AddressRouteGroup] = {}
    for row in excel_rows:
        raw_address = row.values.get(address_column)
        address = "" if raw_address is None else str(raw_address).strip()
        resolution = resolver.resolve_address(address)
        region = resolution.canonical_region
        ambiguous_region = resolution.status == "AMBIGUOUS_REGION"

        if region:
            label = region
            aliases = resolver.matching_region_aliases(address, region)
            # If the region was inferred from an old district or a distinctive
            # industrial park, keep that legacy locality as a file-selection
            # hint (e.g. BinhDuong.pdf rather than another merged-region PDF).
            if not aliases and resolution.old_province:
                aliases = [normalize_text(resolution.old_province)]
            # Prefer PDFs whose filenames contain the explicit locality as it
            # appears in this row (e.g. BinhDuong.pdf for an old Bình Dương
            # address). Fall back to the consolidated-region PDF when the
            # legacy-specific file is not present.
            alias_matches = [
                file_name for file_name in pdf_file_names
                if pdf_identities.get(file_name) == region
                and any(_filename_matches_alias(file_name, alias) for alias in aliases)
            ]
            suggested = alias_matches or list(pdf_by_region.get(region, []))
            # Rows whose old/current address spellings route to different PDFs
            # must remain in different groups. Otherwise a legacy Bình Dương
            # row could accidentally be searched in TPHCM.pdf just because
            # another row in the same consolidated province routes there.
            selection_signature = hashlib.sha1(
                "\0".join(sorted(suggested)).encode("utf-8")
            ).hexdigest()[:10]
            route_key = f"REGION:{region}|PDF:{selection_signature}"
        else:
            address_key = normalize_text(address) or f"ROW{row.row_number}"
            route_key = f"UNRESOLVED:{address_key}"
            label = f"Chưa xác định địa bàn: {address or '(trống)'}"
            suggested = []

        group = groups.get(route_key)
        if group is None:
            group = AddressRouteGroup(
                route_key=route_key,
                label=label,
                region=region,
                suggested_pdf_names=suggested,
                ambiguous=ambiguous_region,
            )
            groups[route_key] = group
        else:
            # A group may contain both old and new spellings. Merge the PDF
            # candidates selected for each row without losing prior routes.
            for name in suggested:
                if name not in group.suggested_pdf_names:
                    group.suggested_pdf_names.append(name)
        group.row_numbers.append(int(row.row_number))
        if address and address not in group.address_examples and len(group.address_examples) < 3:
            group.address_examples.append(address)
        if resolution.note and resolution.note not in group.resolution_notes and len(group.resolution_notes) < 5:
            group.resolution_notes.append(resolution.note)
        if resolution.old_province and resolution.old_province not in group.legacy_names:
            group.legacy_names.append(resolution.old_province)

    return sorted(groups.values(), key=lambda item: (item.region is None, item.label.casefold()))


def route_files_for_group(
    group: AddressRouteGroup,
    route_mapping: dict[str, list[str]],
    resolver: AdminAddressResolver | None = None,
) -> list[str]:
    """Resolve legacy route keys from older callers to the canonical key."""
    direct = route_mapping.get(group.route_key)
    if direct is not None:
        return list(dict.fromkeys(direct))
    resolver = resolver or AdminAddressResolver()
    matches: list[str] = []
    if group.region:
        for key, names in route_mapping.items():
            if not key.upper().startswith("REGION:"):
                continue
            alias = key.split(":", 1)[1].split("|", 1)[0]
            if resolver.canonical_region(alias) == group.region:
                matches.extend(names)
    return list(dict.fromkeys(matches))


def build_route_summary(
    groups: list[AddressRouteGroup],
    route_mapping: dict[str, list[str]],
    resolver: AdminAddressResolver | None = None,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for group in groups:
        selected = route_files_for_group(group, route_mapping, resolver)
        rows.append(
            {
                "Địa bàn sau chuẩn hóa": group.region or "CHƯA XÁC ĐỊNH",
                "Địa danh cũ nhận diện": "; ".join(group.legacy_names),
                "Số dòng Excel": group.row_count,
                "Địa chỉ mẫu": " | ".join(group.address_examples),
                "PDF tự động chọn": "; ".join(selected),
                "Trạng thái định tuyến": "ĐÃ ĐỊNH TUYẾN" if selected else "CHƯA XÁC ĐỊNH PDF",
                "Ghi chú chuẩn hóa": " | ".join(group.resolution_notes),
            }
        )
    return rows
