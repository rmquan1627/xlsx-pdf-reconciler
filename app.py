from __future__ import annotations

import hashlib
import time
from collections import Counter, defaultdict
from typing import Any

import pandas as pd
import streamlit as st

from application.dto import ReconciliationRequest
from application.workflows import ReconciliationService
from infrastructure.container import build_reconciliation_service
from presentation.theme import inject_clean_theme as _inject_clean_theme
from presentation.onboarding import show_first_run_guide as _show_first_run_guide
from presentation.excel_helpers import (
    preferred_sheet as _preferred_sheet,
    find_column as _find_column,
    safe_output_name as _safe_output_name,
    row_status as _row_status,
    result_preview as _result_preview,
)
from presentation.routing_panel import (
    auto_route_mapping as _auto_route_mapping,
    show_auto_routes as _show_auto_routes,
)

from src.admin_address import AdminAddressResolverStore
from src.excel_reader import ExcelReader
from src.excel_result_writer import ExcelResultWriter
from src.normalizer import normalize_text
from src.ocr_service import OCRUnavailableError, create_ocr_service
from src.routing import build_address_route_groups
from src.runtime_paths import get_bundle_root, get_user_data_dir, sync_bundled_file


def _read_build_id() -> str:
    version_file = get_bundle_root() / "VERSION"
    try:
        return f"v{version_file.read_text(encoding='utf-8').strip()}"
    except OSError:
        return "source-build"


BUILD_ID = _read_build_id()
MAX_XLSX_SIZE_MB = 100
MAX_PDF_SIZE_MB = 100

NAME_COLUMN_ALIASES = (
    "TEN KHACH HANG", "TEN DOANH NGHIEP", "TEN CONG TY", "TEN CO SO", "TEN DON VI"
)
ADDRESS_COLUMN_ALIASES = (
    "DIA CHI", "DIA CHI CONG TY", "DIA CHI DOANH NGHIEP", "DIA CHI TRU SO", "DIA DIEM"
)

st.set_page_config(page_title="XLSX-PDF Reconciler", page_icon="🔎", layout="wide", initial_sidebar_state="collapsed")








@st.cache_resource(show_spinner=False)
def _load_admin_resolver() -> tuple[Any, str | None]:
    """Load the public old/new administrative crosswalk once and cache locally."""
    cache_path = get_user_data_dir() / "admin_crosswalk" / "xa-cu-moi.csv"
    bundled_crosswalk = get_bundle_root() / "data" / "admin_crosswalk" / "xa-cu-moi.csv"
    sync_bundled_file(bundled_crosswalk, cache_path)
    return AdminAddressResolverStore(cache_path).load(allow_download=True)
















def main() -> None:
    _inject_clean_theme()
    if _show_first_run_guide():
        return
    st.markdown('<div class="mt-eyebrow">LOCAL DOCUMENT RECONCILIATION</div>', unsafe_allow_html=True)
    st.title("XLSX-PDF Reconciler")
    st.caption(f"CLOSED BETA · {BUILD_ID} · Xử lý tài liệu trực tiếp trên máy tính")
    st.markdown('<p class="mt-lead">Tải một danh sách Excel, chọn các PDF địa phương và để phần mềm tự định tuyến, OCR, xác minh rồi xuất file kết quả.</p>', unsafe_allow_html=True)
    st.caption(
        "Tài liệu được xử lý local. Ứng dụng tự tải/cached bảng địa giới công khai lần đầu "
        "(CC BY 4.0); chỉ bảng tham chiếu được tải, file Excel/PDF của bạn không được gửi đi."
    )
    st.caption(
        "Nguồn bảng xã/phường cũ → mới: HuyChuong/vietnam-administrative-units · CC BY 4.0 · "
        "đối chiếu chính thức tại Cục Thống kê."
    )

    st.subheader("Bước 1 — Import và xác nhận file Excel")
    xlsx_file = st.file_uploader(
        "Chọn file Excel nguồn (.xlsx)", type=["xlsx"], accept_multiple_files=False
    )
    if xlsx_file is None:
        st.info("Bắt đầu bằng cách tải lên file Excel khách hàng.")
        return
    if xlsx_file.size > MAX_XLSX_SIZE_MB * 1024 * 1024:
        st.error(f"File Excel vượt giới hạn {MAX_XLSX_SIZE_MB} MB.")
        return

    xlsx_bytes = xlsx_file.getvalue()
    excel_reader = ExcelReader()
    try:
        sheets = excel_reader.list_sheets(xlsx_bytes)
    except Exception as exc:
        st.error(f"Không đọc được file Excel: {exc}")
        return

    setup_col1, setup_col2 = st.columns(2)
    with setup_col1:
        selected_sheet = st.selectbox(
            "Sheet chứa danh sách công ty",
            sheets,
            index=sheets.index(_preferred_sheet(sheets)),
        )
    with setup_col2:
        header_row = int(st.number_input("Dòng tiêu đề Excel", min_value=1, max_value=100, value=1, step=1))

    try:
        excel_data = excel_reader.read_sheet(
            xlsx_bytes,
            file_name=xlsx_file.name,
            sheet_name=selected_sheet,
            header_row=header_row,
        )
    except Exception as exc:
        st.error(f"Không đọc được sheet Excel: {exc}")
        return

    default_name = _find_column(excel_data.columns, NAME_COLUMN_ALIASES)
    default_address = _find_column(excel_data.columns, ADDRESS_COLUMN_ALIASES)
    col1, col2 = st.columns(2)
    with col1:
        key_column = st.selectbox(
            "Cột TÊN CÔNG TY (dùng để tìm trong PDF)",
            excel_data.columns,
            index=excel_data.columns.index(default_name) if default_name else 0,
        )
    with col2:
        address_column = st.selectbox(
            "Cột ĐỊA CHỈ CÔNG TY (dùng để định tuyến PDF và xác minh)",
            excel_data.columns,
            index=excel_data.columns.index(default_address) if default_address else 0,
        )

    if key_column == address_column:
        st.error("Cột tên công ty và cột địa chỉ phải khác nhau.")
        return

    preview = pd.DataFrame(
        [
            {
                "Dòng Excel": row.row_number,
                "Tên công ty": row.values.get(key_column),
                "Địa chỉ": row.values.get(address_column),
            }
            for row in excel_data.rows[:12]
        ]
    )
    st.dataframe(preview, use_container_width=True, hide_index=True)
    valid_names = sum(bool(normalize_text(row.values.get(key_column))) for row in excel_data.rows)
    valid_addresses = sum(bool(normalize_text(row.values.get(address_column))) for row in excel_data.rows)
    st.caption(
        f"Sheet **{selected_sheet}**: {len(excel_data.rows)} dòng · "
        f"{valid_names} dòng có tên · {valid_addresses} dòng có địa chỉ."
    )
    excel_confirm_key = hashlib.sha1(
        xlsx_bytes + f"|{selected_sheet}|{header_row}|{key_column}|{address_column}".encode("utf-8")
    ).hexdigest()[:12]
    excel_confirmed = st.checkbox(
        "Tôi xác nhận đúng Sheet, cột Tên công ty và cột Địa chỉ để bắt đầu định tuyến PDF.",
        key=f"confirm_excel_mapping_{excel_confirm_key}",
    )
    if not excel_confirmed:
        st.info("Hãy xác nhận cấu trúc Excel trước khi tải và gán PDF.")
        return

    st.subheader("Bước 2 — Chọn các PDF danh sách")
    pdf_files = st.file_uploader(
        "Chọn nhiều file PDF ở các tỉnh/thành cần kiểm tra",
        type=["pdf"],
        accept_multiple_files=True,
    )
    if not pdf_files:
        st.info("Tải lên một hoặc nhiều PDF sau khi xác nhận Excel.")
        return

    too_large = [file.name for file in pdf_files if file.size > MAX_PDF_SIZE_MB * 1024 * 1024]
    if too_large:
        st.error("Các PDF vượt giới hạn 100 MB: " + ", ".join(too_large))
        return
    names = [file.name for file in pdf_files]
    if len(names) != len(set(names)):
        st.error("Có nhiều file PDF trùng tên. Hãy đổi tên file để ứng dụng phân biệt nguồn.")
        return

    with st.spinner("Đang nạp dữ liệu địa giới cũ → mới và tự định tuyến PDF..."):
        address_resolver, admin_data_warning = _load_admin_resolver()
    if admin_data_warning:
        st.warning(admin_data_warning)
    else:
        st.success(
            f"Đã nạp dữ liệu địa giới {address_resolver.data_version}: "
            f"{len(address_resolver.crosswalk_rows):,} dòng xã/phường cũ → mới. "
            "Địa chỉ được chuẩn hóa và định tuyến tự động; dữ liệu tham chiếu được lưu local cho các lần chạy sau."
        )

    route_started = time.perf_counter()
    with st.spinner(f"Đang phân tích và định tuyến {len(excel_data.rows):,} địa chỉ theo danh sách PDF..."):
        groups = build_address_route_groups(
            excel_data.rows,
            address_column=address_column,
            pdf_file_names=names,
            resolver=address_resolver,
        )
        route_mapping = _auto_route_mapping(groups)
    _show_auto_routes(groups, route_mapping)
    st.caption(f"Đã hoàn tất phân loại địa chỉ trong {time.perf_counter() - route_started:.2f} giây.")

    with st.expander("Tùy chọn OCR (có thể giữ mặc định)", expanded=False):
        ocr_engine = st.selectbox("OCR engine", ["tesseract", "paddleocr"], index=0)
        psm = st.selectbox("Tesseract PSM", [11, 6], index=0)
        render_dpi = st.select_slider("Độ phân giải OCR", [120, 150, 180, 200, 250, 300], value=150)
        auto_rotate = st.checkbox("Tự nhận diện hướng từng trang và thử lật khi cần", value=True)
        ocr_threshold = st.slider("Ngưỡng OCR confidence", 0.0, 1.0, 0.80, 0.05)
        fuzzy_cutoff = st.slider("Ngưỡng gợi ý tên gần giống", 50, 100, 85, 1)

    if not any(route_mapping.values()):
        st.warning(
            "Chưa có dòng nào tự định tuyến được tới PDF. Bạn vẫn có thể xuất workbook; "
            "các dòng này sẽ được ghi CHƯA XÁC ĐỊNH PDF thay vì bị bỏ qua."
        )

    settings_signature = (
        f"{selected_sheet}|{header_row}|{key_column}|{address_column}|{ocr_engine}|{psm}|"
        f"{render_dpi}|{auto_rotate}|{ocr_threshold}|{fuzzy_cutoff}|{route_mapping}|{address_resolver.data_version}"
    ).encode("utf-8")
    signature = hashlib.sha256(
        xlsx_bytes
        + b"".join(hashlib.sha256(file.getvalue()).digest() for file in pdf_files)
        + settings_signature
    ).hexdigest()
    if st.session_state.get("input_signature") != signature:
        for state_key in (
            "result_bytes", "result_details", "result_pdf_summaries", "result_route_summaries", "result_warnings", "result_name"
        ):
            st.session_state.pop(state_key, None)
        st.session_state["input_signature"] = signature

    if st.button("ĐỐI CHIẾU VÀ XUẤT EXCEL KẾT QUẢ", type="primary", use_container_width=True):
        progress = st.progress(0, text="Đang chuẩn bị xử lý...")
        try:
            progress.progress(0.05, text="Đang kiểm tra OCR engine...")
            ocr_service = None
            ocr_setup_warning = None
            try:
                if ocr_engine == "tesseract":
                    ocr_service = create_ocr_service(
                        "tesseract", language="vie+eng", rotation_degrees=0,
                        page_segmentation_mode=int(psm), timeout_seconds=45,
                    )
                else:
                    ocr_service = create_ocr_service("paddleocr", language="vi", rotation_degrees=0)
            except OCRUnavailableError as exc:
                # Keep native-text PDFs usable even when OCR is not installed.
                ocr_setup_warning = str(exc)

            pdf_bytes_by_name = {file.name: file.getvalue() for file in pdf_files}
            progress.progress(0.10, text="Đang đọc PDF được gán theo địa chỉ...")
            result = build_reconciliation_service().execute(
                ReconciliationRequest(
                    source_xlsx=xlsx_bytes,
                    excel_data=excel_data,
                    key_column=key_column,
                    address_column=address_column,
                    pdf_bytes_by_name=pdf_bytes_by_name,
                    route_mapping=route_mapping,
                    render_dpi=int(render_dpi),
                    ocr_threshold=float(ocr_threshold),
                    page_segmentation_mode=int(psm),
                    auto_detect_orientation=bool(auto_rotate),
                    ocr_service=ocr_service,
                    fuzzy_cutoff=int(fuzzy_cutoff),
                    address_resolver=address_resolver,
                )
            )
            warnings = list(result.warnings)
            if admin_data_warning:
                warnings.insert(0, admin_data_warning)
            if ocr_setup_warning:
                warnings.insert(0, "OCR engine chưa sẵn sàng; PDF text vẫn được xử lý, trang scan được giữ ở trạng thái cần kiểm tra. " + ocr_setup_warning)
            st.session_state["result_bytes"] = result.output_bytes
            st.session_state["result_details"] = result.details
            st.session_state["result_pdf_summaries"] = result.pdf_summaries
            st.session_state["result_route_summaries"] = result.route_summaries
            st.session_state["result_warnings"] = warnings
            st.session_state["result_name"] = _safe_output_name(xlsx_file.name)
            progress.progress(1.0, text="Đã hoàn tất đối chiếu theo địa chỉ.")
        except Exception as exc:
            progress.empty()
            st.error(f"Không thể hoàn thành đối chiếu: {type(exc).__name__}: {exc}")
            return
        progress.empty()

    if "result_bytes" not in st.session_state:
        return

    details = st.session_state["result_details"]
    grouped_details: dict[str, list[Any]] = defaultdict(list)
    for detail in details:
        grouped_details[detail.row_id].append(detail)
    row_statuses = [_row_status(row_details) for row_details in grouped_details.values()]
    counts = Counter(row_statuses)

    st.divider()
    st.subheader("Bước 4 — Kết quả đối chiếu")
    status_order = ["MATCH", "MISMATCH", "MISSING_IN_PDF", "REVIEW", "OCR_LOW_CONF", "NO_PDF_ROUTE", "PARSE_ERROR"]
    labels = [ExcelResultWriter.STATUS_LABELS.get(status, status) for status in status_order]
    for start in range(0, len(status_order), 3):
        metric_columns = st.columns(3)
        for column, status, label in zip(metric_columns, status_order[start:start + 3], labels[start:start + 3], strict=False):
            column.metric(label, counts.get(status, 0))

    route_summaries = st.session_state.get("result_route_summaries", [])
    if route_summaries:
        with st.expander("Xem lại địa chỉ đã được định tuyến", expanded=False):
            st.dataframe(pd.DataFrame(route_summaries), use_container_width=True, hide_index=True)
    pdf_summaries = st.session_state.get("result_pdf_summaries", [])
    if pdf_summaries:
        with st.expander("Tình trạng xử lý các PDF", expanded=False):
            st.dataframe(pd.DataFrame(pdf_summaries), use_container_width=True, hide_index=True)
    warnings = st.session_state.get("result_warnings", [])
    if warnings:
        with st.expander(f"Cảnh báo và trang cần kiểm tra ({len(warnings)})", expanded=False):
            for warning in warnings:
                st.warning(warning)

    st.dataframe(_result_preview(details), use_container_width=True, hide_index=True)
    st.download_button(
        "TẢI FILE EXCEL KẾT QUẢ",
        data=st.session_state["result_bytes"],
        file_name=st.session_state["result_name"],
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
        use_container_width=True,
    )
    st.caption(
        "Mỗi hàng Excel chỉ được kiểm tra trong PDF tự chọn theo địa bàn sau chuẩn hóa. Tên công ty phải khớp chính xác; "
        "địa chỉ cũ/mới được quy đổi bằng bảng địa giới nếu có ánh xạ duy nhất. Trường hợp địa chỉ cũ bị chia thành nhiều xã/phường "
        "mới sẽ được giữ ở CẦN KIỂM TRA thay vì đoán. Fuzzy chỉ là gợi ý."
    )


if __name__ == "__main__":
    main()
