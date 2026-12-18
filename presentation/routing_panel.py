from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from src.routing import build_route_summary


def auto_route_mapping(groups: list[Any]) -> dict[str, list[str]]:
    return {group.route_key: list(group.suggested_pdf_names) for group in groups}


def show_auto_routes(groups: list[Any], route_mapping: dict[str, list[str]]) -> None:
    st.subheader("Bước 3 — Tự chuẩn hóa địa chỉ cũ/mới và chọn PDF")
    st.caption(
        "Ứng dụng tự chuyển địa danh hành chính cũ sang địa bàn hiện hành, ưu tiên PDF có tên địa danh cũ "
        "nếu bạn tải lên; nếu không có, dùng PDF tỉnh/thành mới. Không yêu cầu nhập mapping thủ công."
    )
    summary_rows = build_route_summary(groups, route_mapping)
    if summary_rows:
        st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)
    unresolved_rows = sum(group.row_count for group in groups if not route_mapping.get(group.route_key))
    routed_rows = sum(group.row_count for group in groups if route_mapping.get(group.route_key))
    col1, col2, col3 = st.columns(3)
    col1.metric("Dòng đã tự xác định PDF", routed_rows)
    col2.metric("Dòng chưa đủ địa bàn/PDF", unresolved_rows)
    col3.metric("Nhóm địa bàn", len(groups))
    st.info(
        "Các dòng không xác định được tỉnh/thành hoặc không có PDF cùng địa bàn sẽ được ghi "
        "CHƯA XÁC ĐỊNH PDF trong Excel; phần mềm không bắt người dùng nhập mapping và không đoán."
    )
