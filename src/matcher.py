from __future__ import annotations

from typing import Any

from rapidfuzz import process, fuzz

from .models import ExcelSheetData, OCRMention, PDFPage, PDFRecord, ReconciliationDetail
from .normalizer import normalize_text, normalize_value
from .result_classifier import ClassificationInput, ResultClassifier


class Matcher:
    def __init__(self, classifier: ResultClassifier | None = None) -> None:
        self.classifier = classifier or ResultClassifier()

    def reconcile(
        self,
        excel_data: ExcelSheetData,
        pdf_records: list[PDFRecord],
        *,
        excel_key_column: str,
        compare_fields: list[dict[str, Any]] | None = None,
        fuzzy_suggestions: bool = True,
        fuzzy_score_cutoff: int = 85,
        ocr_threshold: float = 0.80,
        ocr_mentions: list[OCRMention] | None = None,
        ocr_pages: list[PDFPage] | None = None,
        unverified_pdf_pages: list[PDFPage] | None = None,
        include_pdf_only: bool = False,
        address_resolver: Any = None,
    ) -> list[ReconciliationDetail]:
        compare_fields = compare_fields or [{"field": "company_name", "excel_column": excel_key_column, "pdf_field": "company_name", "type": "text"}]
        ocr_mentions = ocr_mentions or []
        ocr_pages = ocr_pages or []
        unverified_pdf_pages = unverified_pdf_pages or []
        uncertain_pages = list({
            (page.file_name, page.page_number): page
            for page in [*ocr_pages, *unverified_pdf_pages]
        }.values())
        pdf_index: dict[str, list[PDFRecord]] = {}
        for record in pdf_records:
            key = normalize_text(record.fields.get("company_name"))
            if key:
                pdf_index.setdefault(key, []).append(record)
        choices = list(pdf_index.keys())
        matched_pdf_ids: set[str] = set()
        details: list[ReconciliationDetail] = []
        excel_key_counts: dict[str, int] = {}
        for excel_row in excel_data.rows:
            normalized_key = normalize_text(excel_row.values.get(excel_key_column))
            if normalized_key:
                excel_key_counts[normalized_key] = excel_key_counts.get(normalized_key, 0) + 1

        for excel_row in excel_data.rows:
            excel_key_raw = excel_row.values.get(excel_key_column)
            excel_key = normalize_text(excel_key_raw)
            row_id = f"{excel_data.sheet_name}:{excel_row.row_number}"
            excel_key_source = excel_row.sources.get(excel_key_column)

            if not excel_key:
                details.append(
                    ReconciliationDetail(
                        row_id=row_id,
                        excel_key_raw=excel_key_raw,
                        pdf_key_raw=None,
                        field_name="company_name",
                        excel_raw_value=excel_key_raw,
                        pdf_raw_value=None,
                        excel_normalized_value="",
                        pdf_normalized_value=None,
                        status=ResultClassifier.REVIEW,
                        reason="Dòng Excel không có khóa định danh; vẫn được giữ lại trong kết quả.",
                        excel_source=excel_key_source,
                    )
                )
                continue

            if excel_key_counts.get(excel_key, 0) > 1:
                details.append(
                    ReconciliationDetail(
                        row_id=row_id,
                        excel_key_raw=excel_key_raw,
                        pdf_key_raw=None,
                        field_name="company_name",
                        excel_raw_value=excel_key_raw,
                        pdf_raw_value=None,
                        excel_normalized_value=excel_key,
                        pdf_normalized_value=None,
                        status=ResultClassifier.REVIEW,
                        reason="Khóa chuẩn hóa bị trùng trong Excel; cần xác nhận bản ghi đích.",
                        excel_source=excel_key_source,
                        match_method="duplicate_excel_key",
                    )
                )
                continue

            candidates = pdf_index.get(excel_key, [])
            if len(candidates) > 1:
                # Use address as a secondary exact discriminator when the user
                # has an address column. A company name alone may refer to
                # multiple facilities or branches in the same PDF set.
                address_map = next(
                    (item for item in compare_fields if item.get("field") == "address"),
                    None,
                )
                if address_map:
                    excel_address_raw = excel_row.values.get(str(address_map["excel_column"]))
                    if address_resolver is not None:
                        address_candidates = []
                        for item in candidates:
                            address_equal, _, _, _ = address_resolver.compare_addresses(
                                excel_address_raw,
                                item.fields.get(str(address_map.get("pdf_field", "address"))),
                            )
                            if address_equal is True:
                                address_candidates.append(item)
                    else:
                        excel_address = normalize_text(excel_address_raw)
                        address_candidates = [
                            item for item in candidates
                            if excel_address and normalize_text(item.fields.get(str(address_map.get("pdf_field", "address")))) == excel_address
                        ]
                    if len(address_candidates) == 1:
                        candidates = address_candidates
                if len(candidates) > 1:
                    matched_pdf_ids.update(item.record_id for item in candidates)
                    details.append(
                        ReconciliationDetail(
                            row_id=row_id,
                            excel_key_raw=excel_key_raw,
                            pdf_key_raw=" | ".join(str(item.fields.get("company_name", "")) for item in candidates),
                            field_name="company_name",
                            excel_raw_value=excel_key_raw,
                            pdf_raw_value=[item.fields.get("company_name") for item in candidates],
                            excel_normalized_value=excel_key,
                            pdf_normalized_value=[normalize_text(item.fields.get("company_name")) for item in candidates],
                            status=ResultClassifier.REVIEW,
                            reason="Tên doanh nghiệp trùng trong PDF; địa chỉ không phân biệt được duy nhất các cơ sở.",
                            excel_source=excel_key_source,
                            pdf_source=candidates[0].sources.get("company_name"),
                            match_method="exact_name_address_ambiguous",
                            suggested_candidates=[
                                {
                                    "pdf_value": item.fields.get("company_name"),
                                    "address": item.fields.get("address"),
                                    "file_name": item.file_name,
                                    "page_number": item.page_number,
                                }
                                for item in candidates
                            ],
                        )
                    )
                    continue

            if not candidates:
                suggestions: list[dict[str, Any]] = []
                if fuzzy_suggestions and choices:
                    for candidate, score, _ in process.extract(
                        excel_key,
                        choices,
                        scorer=fuzz.ratio,
                        limit=3,
                        score_cutoff=fuzzy_score_cutoff,
                    ):
                        record = pdf_index[candidate][0]
                        address_map = next(
                            (item for item in compare_fields if item.get("field") == "address"),
                            None,
                        )
                        excel_address_raw = excel_row.values.get(str(address_map["excel_column"])) if address_map else None
                        pdf_address = record.fields.get(str(address_map.get("pdf_field", "address"))) if address_map else None
                        if address_map and address_resolver is not None:
                            address_equal, _, _, _ = address_resolver.compare_addresses(
                                excel_address_raw, pdf_address
                            )
                            address_exact = address_equal is True
                        else:
                            excel_address = normalize_text(excel_address_raw)
                            address_exact = bool(excel_address and normalize_text(pdf_address) == excel_address)
                        suggestions.append(
                            {
                                "pdf_value": record.fields.get("company_name"),
                                "address": pdf_address,
                                "address_exact": address_exact,
                                "score": float(score),
                                "file_name": record.file_name,
                                "page_number": record.page_number,
                            }
                        )
                mention = next(
                    (item for item in ocr_mentions if normalize_text(item.searched_value) == excel_key),
                    None,
                )
                if mention:
                    conf = mention.source.confidence
                    status, reason = self.classifier.classify(
                        ClassificationInput(
                            exact_key_found=False,
                            ocr_confidence=conf,
                            ocr_threshold=ocr_threshold,
                            unstructured_ocr_evidence=True,
                        )
                    )
                    details.append(
                        ReconciliationDetail(
                            row_id=row_id,
                            excel_key_raw=excel_key_raw,
                            pdf_key_raw=mention.raw_snippet,
                            field_name="company_name",
                            excel_raw_value=excel_key_raw,
                            pdf_raw_value=mention.raw_snippet,
                            excel_normalized_value=excel_key,
                            pdf_normalized_value=None,
                            status=status,
                            reason=reason,
                            excel_source=excel_key_source,
                            pdf_source=mention.source,
                            match_method="ocr_page_text_contains_key",
                            confidence=conf,
                        )
                    )
                else:
                    if suggestions:
                        status, reason = self.classifier.classify(
                            ClassificationInput(fuzzy_suggestion_found=True)
                        )
                        pdf_source = None
                        pdf_raw = None
                        method = "fuzzy_suggestion"
                        confidence = None
                    elif uncertain_pages:
                        # Any unverified scan/native table page can hide a record.
                        # Do not turn extractor gaps into a false MISSING_IN_PDF.
                        status = ResultClassifier.REVIEW
                        first_uncertain = uncertain_pages[0]
                        page_refs = ", ".join(
                            f"{page.file_name} trang {page.page_number}"
                            for page in uncertain_pages[:5]
                        )
                        if len(uncertain_pages) > 5:
                            page_refs += f" và {len(uncertain_pages) - 5} trang khác"
                        reason = (
                            f"Không tìm thấy khóa trong các dòng PDF đã trích xuất; có "
                            f"{len(uncertain_pages)} trang PDF chưa trích xuất được thành "
                            f"bảng có cấu trúc ({page_refs}), nên chưa thể kết luận MISSING_IN_PDF."
                        )
                        pdf_source = first_uncertain.source
                        pdf_raw = None
                        method = "pdf_extraction_unverified"
                        confidence = None
                    else:
                        status, reason = self.classifier.classify(
                            ClassificationInput(fuzzy_suggestion_found=False)
                        )
                        pdf_source = None
                        pdf_raw = None
                        method = "exact_only"
                        confidence = None
                    details.append(
                        ReconciliationDetail(
                            row_id=row_id,
                            excel_key_raw=excel_key_raw,
                            pdf_key_raw=pdf_raw,
                            field_name="company_name",
                            excel_raw_value=excel_key_raw,
                            pdf_raw_value=pdf_raw,
                            excel_normalized_value=excel_key,
                            pdf_normalized_value=None,
                            status=status,
                            reason=reason,
                            excel_source=excel_key_source,
                            pdf_source=pdf_source,
                            match_method=method,
                            confidence=confidence,
                            suggested_candidates=suggestions,
                        )
                    )
                continue

            pdf_record = candidates[0]
            matched_pdf_ids.add(pdf_record.record_id)
            field_results: list[tuple[bool, bool]] = []
            for field_map in compare_fields:
                logical_field = str(field_map.get("field", field_map.get("excel_column", "field")))
                excel_column = str(field_map["excel_column"])
                pdf_field = str(field_map.get("pdf_field", logical_field))
                value_type = str(field_map.get("type", "text"))
                excel_raw = excel_row.values.get(excel_column)
                pdf_raw = pdf_record.fields.get(pdf_field)
                options = field_map.get("normalization", {}) or {}
                address_comparison_note = ""
                address_compare_review = False
                if logical_field == "address" and address_resolver is not None and not (
                    excel_raw is None or (isinstance(excel_raw, str) and not excel_raw.strip())
                    or pdf_raw is None or (isinstance(pdf_raw, str) and not pdf_raw.strip())
                ):
                    address_equal, excel_address_result, pdf_address_result, address_comparison_note = (
                        address_resolver.compare_addresses(excel_raw, pdf_raw)
                    )
                    excel_norm = excel_address_result.normalized_address
                    pdf_norm = pdf_address_result.normalized_address
                    address_compare_review = address_equal is None
                    equal = bool(address_equal) if address_equal is not None else False
                else:
                    excel_norm = normalize_value(excel_raw, value_type, **options)
                    pdf_norm = normalize_value(pdf_raw, value_type, **options)
                    equal = excel_norm == pdf_norm

                missing_pdf = pdf_raw is None or (isinstance(pdf_raw, str) and not pdf_raw.strip())
                missing_excel = excel_raw is None or (isinstance(excel_raw, str) and not excel_raw.strip())
                missing_value = missing_pdf or missing_excel
                if missing_value:
                    equal = False
                field_results.append((equal, missing_value))
                confidence = pdf_record.confidence
                if missing_value:
                    status = ResultClassifier.REVIEW
                    missing_side = "Excel" if missing_excel else "PDF"
                    reason = f"Thiếu giá trị ở nguồn {missing_side} tại trường '{logical_field}'; cần kiểm tra bổ sung."
                    if confidence is not None and pdf_record.extraction_method in {"ocr", "ocr_grid"} and confidence < ocr_threshold:
                        status = ResultClassifier.OCR_LOW_CONF
                        reason += f" OCR confidence {confidence:.2f} thấp hơn ngưỡng {ocr_threshold:.2f}."
                elif address_compare_review:
                    status = ResultClassifier.REVIEW
                    reason = address_comparison_note or "Địa chỉ cũ/mới chưa thể quy đổi duy nhất; cần kiểm tra."
                else:
                    status, reason = self.classifier.classify(
                        ClassificationInput(
                            exact_key_found=True,
                            values_equal=equal,
                            ocr_confidence=confidence if pdf_record.extraction_method in {"ocr", "ocr_grid"} else None,
                            ocr_threshold=ocr_threshold,
                        )
                    )
                    if logical_field == "address" and address_resolver is not None:
                        reason = address_comparison_note or reason
                    elif logical_field == "address" and not equal:
                        reason = (
                            "Tên doanh nghiệp đã khớp nhưng địa chỉ khác sau chuẩn hóa; "
                            "cần xác minh sai địa chỉ hay thay đổi cách ghi/địa giới hành chính."
                        )
                details.append(
                    ReconciliationDetail(
                        row_id=row_id,
                        excel_key_raw=excel_key_raw,
                        pdf_key_raw=pdf_record.fields.get("company_name"),
                        field_name=logical_field,
                        excel_raw_value=excel_raw,
                        pdf_raw_value=pdf_raw,
                        excel_normalized_value=str(excel_norm) if excel_norm is not None else None,
                        pdf_normalized_value=str(pdf_norm) if pdf_norm is not None else None,
                        status=status,
                        reason=reason,
                        excel_source=excel_row.sources.get(excel_column),
                        pdf_source=pdf_record.sources.get(pdf_field) or pdf_record.sources.get("company_name"),
                        match_method=(
                            "exact_normalized_key_admin_crosswalk"
                            if logical_field == "address" and address_resolver is not None
                            else "exact_normalized_key"
                        ),
                        confidence=confidence,
                    )
                )

        if include_pdf_only:
            for record in pdf_records:
                if record.record_id in matched_pdf_ids:
                    continue
                is_ocr_record = record.extraction_method in {"ocr", "ocr_grid"}
                if is_ocr_record and record.confidence is not None and record.confidence < ocr_threshold:
                    status, reason = self.classifier.classify(
                        ClassificationInput(
                            ocr_confidence=record.confidence,
                            ocr_threshold=ocr_threshold,
                        )
                    )
                else:
                    status = ResultClassifier.MISSING_IN_XLSX
                    reason = "Bản ghi PDF không có khóa tương ứng trong Excel."
                details.append(
                    ReconciliationDetail(
                        row_id=f"PDF:{record.file_name}:p{record.page_number}:{record.record_id}",
                        excel_key_raw=None,
                        pdf_key_raw=record.fields.get("company_name"),
                        field_name="company_name",
                        excel_raw_value=None,
                        pdf_raw_value=record.fields.get("company_name"),
                        excel_normalized_value=None,
                        pdf_normalized_value=normalize_text(record.fields.get("company_name")),
                        status=status,
                        reason=reason,
                        pdf_source=record.sources.get("company_name"),
                        match_method="pdf_only_check",
                        confidence=record.confidence,
                    )
                )
        return details
