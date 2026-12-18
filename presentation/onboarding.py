from __future__ import annotations

import streamlit as st

from src.runtime_paths import get_user_data_dir

ONBOARDING_STEPS = [
    ("Chuẩn bị dữ liệu", "Bạn cần một file Excel .xlsx có tên công ty và địa chỉ công ty, cùng các PDF danh sách theo tỉnh/thành. Có thể chọn nhiều PDF trong một lần.", "File Excel là danh sách gốc. PDF là nguồn để phần mềm tìm và xác minh từng doanh nghiệp."),
    ("Import và xác nhận Excel", "Tải Excel lên, chọn đúng Sheet, dòng tiêu đề, cột Tên công ty và cột Địa chỉ công ty. Xem trước dữ liệu rồi xác nhận.", "Tên công ty dùng để tìm trong PDF. Địa chỉ dùng để định tuyến đúng PDF và xác minh đúng cơ sở."),
    ("Thêm các PDF cần kiểm tra", "Chọn tất cả PDF địa phương bạn muốn đối chiếu, ví dụ Tây Ninh.pdf, TPHCM.pdf, CầnThơ.pdf. Tên file nên thể hiện tỉnh/thành.", "Mỗi dòng Excel sẽ được định tuyến theo địa chỉ. Phần mềm không tự tìm ở PDF thuộc địa bàn khác để tránh ghép nhầm."),
    ("Để phần mềm tự định tuyến", "Ứng dụng tự nhận diện tỉnh/thành cũ và mới. Nếu địa chỉ thiếu tỉnh/thành ở cuối, ứng dụng có thể suy luận từ xã/phường, huyện cũ và khu công nghiệp/khu nhà máy khi đủ bằng chứng.", "Nếu địa chỉ mơ hồ hoặc thiếu PDF tương ứng, dòng đó sẽ được đánh dấu cần kiểm tra/chưa xác định, không tự đoán."),
    ("Chạy OCR và đối chiếu", "Nhấn nút Đối chiếu và xuất Excel kết quả. PDF có text được đọc trực tiếp; trang scan mới cần OCR. Phần mềm có thể nhận diện hướng trang và thử xoay/lật.", "OCR confidence thấp và tên gần giống không được tự xác nhận là khớp. Fuzzy chỉ là gợi ý."),
    ("Tải file kết quả", "Xem thống kê và các dòng cần kiểm tra, sau đó nhấn Tải file Excel kết quả. File mới là bản sao có thêm cột kết quả; file gốc không bị ghi đè.", "Tài liệu Excel/PDF được xử lý trên máy. Chỉ dữ liệu tham chiếu địa giới công khai có thể được tải về lần đầu."),
]


def show_first_run_guide() -> bool:
    """Return True while onboarding is visible; persist completion or skip locally."""
    marker = get_user_data_dir() / "onboarding_completed_v1"
    if marker.exists() or st.session_state.get("onboarding_done_this_session"):
        return False
    step = int(st.session_state.get("onboarding_step", 0))
    st.markdown('<div class="mt-eyebrow">WELCOME · HƯỚNG DẪN LẦN ĐẦU</div>', unsafe_allow_html=True)
    st.title("Bắt đầu đối chiếu trong 3 phút")
    st.markdown('<p class="mt-lead">Làm theo từng bước để đưa danh sách Excel đi tìm trong các PDF địa phương, xác minh địa chỉ và xuất một file kết quả mới.</p>', unsafe_allow_html=True)
    st.progress((step + 1) / len(ONBOARDING_STEPS), text=f"Hướng dẫn {step + 1}/{len(ONBOARDING_STEPS)}")
    title, body, note = ONBOARDING_STEPS[step]
    st.markdown(f'<div class="mt-card"><span class="mt-step">BƯỚC {step + 1:02d}</span><h2 style="margin-top:16px">{title}</h2><p style="font-size:1.02rem;line-height:1.75">{body}</p><p class="mt-small"><b>Lưu ý:</b> {note}</p></div>', unsafe_allow_html=True)
    left, mid, right = st.columns([1, 1, 1])
    with left:
        if step > 0 and st.button("← Quay lại", use_container_width=True):
            st.session_state.onboarding_step = step - 1
            st.rerun()
    with mid:
        if st.button("Bỏ qua hướng dẫn", use_container_width=True):
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text("skipped\n", encoding="utf-8")
            st.session_state.onboarding_done_this_session = True
            st.rerun()
    with right:
        label = "Hoàn tất · Vào ứng dụng" if step == len(ONBOARDING_STEPS) - 1 else "Tiếp tục →"
        if st.button(label, type="primary", use_container_width=True):
            if step == len(ONBOARDING_STEPS) - 1:
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_text("completed\n", encoding="utf-8")
                st.session_state.onboarding_done_this_session = True
            else:
                st.session_state.onboarding_step = step + 1
            st.rerun()
    st.caption("Bạn có thể bỏ qua hướng dẫn. Trạng thái này được lưu trên máy tính và không cần xem lại mỗi lần mở ứng dụng.")
    return True
