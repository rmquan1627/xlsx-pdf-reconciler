from __future__ import annotations

from application.workflows import ReconciliationService
from infrastructure.reconciliation import LegacyRoutedReconciliationAdapter


def build_reconciliation_service() -> ReconciliationService:
    """Composition root for the Closed Beta application workflow."""
    return ReconciliationService(LegacyRoutedReconciliationAdapter())
