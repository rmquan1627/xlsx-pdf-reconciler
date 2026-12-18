from io import BytesIO

from openpyxl import load_workbook

from src.models import ReconciliationDetail, SourceReference
from src.report_generator import ReportGenerator


def test_report_has_summary_details_and_unmatched_sheets():
    item = ReconciliationDetail(
        row_id="Khách hàng:2", excel_key_raw="Công ty Ánh Dương", pdf_key_raw="Công ty Ánh Dương",
        field_name="company_name", excel_raw_value="Công ty Ánh Dương", pdf_raw_value="Công ty Ánh Dương",
        excel_normalized_value="CONGTYANHDUONG", pdf_normalized_value="CONGTYANHDUONG",
        status="MATCH", reason="Khớp", excel_source=SourceReference("xlsx", "x.xlsx", "Khách hàng", 2, "Tên"),
    )
    payload = ReportGenerator().generate([item], excel_file_name="x.xlsx", pdf_file_names=["a.pdf"], sheet_name="Khách hàng")
    wb = load_workbook(BytesIO(payload), data_only=True)
    assert wb.sheetnames == ["Summary", "Details", "Unmatched"]
    assert wb["Details"].max_row == 2
    assert wb["Details"]["I2"].value == "MATCH"
