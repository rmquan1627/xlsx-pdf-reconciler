from __future__ import annotations

from application.dto.reconciliation import ReconciliationRequest, ReconciliationResponse
from domain.ports.reconciliation import RoutedReconciliationPort


class ReconciliationService:
    """Application use case: validate an approved request and run reconciliation."""

    def __init__(self, engine: RoutedReconciliationPort) -> None:
        self._engine = engine

    def execute(self, request: ReconciliationRequest) -> ReconciliationResponse:
        request.validate()
        result = self._engine.run(
            source_xlsx=request.source_xlsx,
            excel_data=request.excel_data,
            key_column=request.key_column,
            address_column=request.address_column,
            pdf_bytes_by_name=request.pdf_bytes_by_name,
            route_mapping=request.route_mapping,
            render_dpi=request.render_dpi,
            ocr_threshold=request.ocr_threshold,
            page_segmentation_mode=request.page_segmentation_mode,
            auto_detect_orientation=request.auto_detect_orientation,
            ocr_service=request.ocr_service,
            fuzzy_cutoff=request.fuzzy_cutoff,
            manual_ocr_mappings=request.manual_ocr_mappings,
            address_resolver=request.address_resolver,
        )
        return ReconciliationResponse(
            output_bytes=result.output_bytes,
            details=result.details,
            pdf_summaries=result.pdf_summaries,
            warnings=result.warnings,
            route_summaries=result.route_summaries,
        )
