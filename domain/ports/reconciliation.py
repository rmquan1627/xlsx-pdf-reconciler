from __future__ import annotations

from typing import Any, Protocol


class RoutedReconciliationPort(Protocol):
    """Port implemented by the infrastructure reconciliation adapter.

    Keyword arguments intentionally mirror the stable v1.3 pipeline contract.
    The application service owns validation and orchestration; the adapter
    owns the concrete legacy reader/OCR/matcher/writer implementation.
    """

    def run(self, **kwargs: Any) -> Any: ...
