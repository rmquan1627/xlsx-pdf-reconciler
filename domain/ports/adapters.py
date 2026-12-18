from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol


class ExcelReaderPort(Protocol):
    def list_sheets(self, source: Any) -> list[str]: ...
    def read_sheet(self, source: Any, **kwargs: Any) -> Any: ...


class PDFReaderPort(Protocol):
    def read_pdf(self, source: Any, **kwargs: Any) -> Any: ...


class OCRPort(Protocol):
    def recognize(self, image: Any) -> Any: ...
    def detect_orientation(self, image: Any) -> Any: ...


class AddressResolverPort(Protocol):
    def resolve_address(self, value: Any) -> Any: ...
    def compare_addresses(self, left: Any, right: Any) -> Any: ...


class ReportWriterPort(Protocol):
    def append_results(self, source_xlsx: bytes, **kwargs: Any) -> bytes: ...


class UserDataStorePort(Protocol):
    def get_path(self, *parts: str) -> Path: ...
