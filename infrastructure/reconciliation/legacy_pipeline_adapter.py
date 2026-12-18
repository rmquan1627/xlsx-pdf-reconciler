from __future__ import annotations

from typing import Any

from src.routed_pipeline import run_routed_reconciliation


class LegacyRoutedReconciliationAdapter:
    """Compatibility adapter around the proven v1.3 routed pipeline.

    This adapter is deliberately thin in Closed Beta 0.2.0. Subsequent phases
    can replace individual readers/OCR/extractors behind domain ports without
    changing the application workflow or Streamlit UI.
    """

    def run(self, **kwargs: Any) -> Any:
        return run_routed_reconciliation(**kwargs)
