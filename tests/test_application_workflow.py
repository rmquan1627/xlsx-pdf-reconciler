from __future__ import annotations

from types import SimpleNamespace

import pytest

from application.dto import ReconciliationRequest
from application.workflows import ReconciliationService
from src.models import ExcelSheetData


class FakeEngine:
    def __init__(self):
        self.kwargs = None

    def run(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            output_bytes=b"result-xlsx",
            details=["detail"],
            pdf_summaries=[{"file": "A.pdf"}],
            warnings=["warning"],
            route_summaries=[{"region": "A"}],
        )


def make_request(**overrides):
    values = dict(
        source_xlsx=b"source-xlsx",
        excel_data=ExcelSheetData("in.xlsx", "Sheet1", 1, ["Company", "Address"], []),
        key_column="Company",
        address_column="Address",
        pdf_bytes_by_name={"A.pdf": b"pdf"},
        route_mapping={"route-a": ["A.pdf"]},
    )
    values.update(overrides)
    return ReconciliationRequest(**values)


def test_reconciliation_service_validates_and_delegates_to_port():
    engine = FakeEngine()
    result = ReconciliationService(engine).execute(make_request(render_dpi=180, fuzzy_cutoff=90))

    assert result.output_bytes == b"result-xlsx"
    assert result.details == ["detail"]
    assert result.pdf_summaries == [{"file": "A.pdf"}]
    assert result.warnings == ["warning"]
    assert result.route_summaries == [{"region": "A"}]
    assert engine.kwargs["render_dpi"] == 180
    assert engine.kwargs["fuzzy_cutoff"] == 90


@pytest.mark.parametrize(
    "overrides, message",
    [
        ({"source_xlsx": b""}, "Workbook"),
        ({"key_column": ""}, "cột tên"),
        ({"key_column": "Address"}, "phải khác nhau"),
        ({"pdf_bytes_by_name": {}}, "ít nhất một PDF"),
        ({"render_dpi": 30}, "render_dpi"),
        ({"ocr_threshold": 2.0}, "ocr_threshold"),
        ({"fuzzy_cutoff": 101}, "fuzzy_cutoff"),
    ],
)
def test_reconciliation_request_rejects_invalid_input(overrides, message):
    with pytest.raises(ValueError, match=message):
        make_request(**overrides).validate()
