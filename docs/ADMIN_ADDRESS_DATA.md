# Dữ liệu chuẩn hóa địa chỉ hành chính cũ → mới

## Mục đích

Tự động xử lý địa chỉ khách hàng có thể trộn địa giới trước và sau đợt sắp xếp cấp tỉnh năm 2025, sau đó chọn đúng PDF địa bàn để kiểm tra.

## Phiên bản hành chính đang sử dụng (kiểm tra 17/12/2026)

Danh mục hiện hành có 34 đơn vị cấp tỉnh. Ba thay đổi năm 2026 được áp dụng trong nhãn chuẩn hóa:

- Thành phố Đồng Nai từ 30/04/2026 — Nghị quyết 30/2026/QH16.
- Thành phố Quảng Ninh từ 01/09/2026 — Nghị quyết 36/2026/QH16.
- Thành phố Bắc Ninh từ 20/09/2026 — Nghị quyết 39/2026/QH16.

Địa chỉ và tên PDF sử dụng tên tỉnh cũ vẫn được nhận diện như alias của thành phố hiện hành.

## Nguồn và giấy phép

- Ánh xạ cấp tỉnh: bảng tĩnh trong `src/admin_address.py`, đối chiếu theo Nghị quyết 202/2025/QH15 và danh mục các đơn vị cấp tỉnh hiện hành (34 đơn vị từ 01/07/2025).
- Ánh xạ cấp xã: `HuyChuong/vietnam-administrative-units`, file `data/xa-cu-moi.csv`, nguồn tải:
  `https://raw.githubusercontent.com/HuyChuong/vietnam-administrative-units/main/data/xa-cu-moi.csv`
- Dataset cung cấp các trường: `ten_xa_cu`, `ten_danh_muc_cu`, `quan_huyen_cu`, `tinh_cu`, `ten_xa_moi`, `ten_tinh`, `pham_vi` và mã đơn vị tương ứng. Ứng dụng dùng `ten_danh_muc_cu` làm alias để nhận diện biến thể tên cũ. Repository mô tả 10.618 dòng ánh xạ; bản dữ liệu được cập nhật theo tài liệu pháp lý đến 20/09/2026, sinh/cập nhật repository ngày 02/11/2026. README của repository ghi nguồn dataset là Địa Chỉ Việt (diachiviet.com), được mirror trong repository HuyChuong.
- Giấy phép dataset: **Creative Commons Attribution 4.0 International (CC BY 4.0)**. Khi phân phối lại dữ liệu phải giữ attribution và license.
- Cơ quan tham chiếu chính thức: Cục Thống kê, danh mục đơn vị hành chính và trang Đối chiếu mới/cũ: `https://danhmuchanhchinh.nso.gov.vn/Doi_Chieu_Moi.aspx`.

Dataset GitHub là dữ liệu tổng hợp/cộng đồng, không được mô tả là endpoint chính thức của Cục Thống kê. Nếu phát hiện khác biệt, văn bản pháp lý và danh mục chính thức có ưu tiên.

## Tải và lưu cache

- Tải tự động khi ứng dụng khởi chạy lần đầu và người dùng đã nạp PDF.
- Cache tại `data/admin_crosswalk/xa-cu-moi.csv` cạnh `app.py`.
- Lần sau sử dụng cache; không cần Internet nếu cache hợp lệ.
- Tải qua HTTPS, giới hạn 16 MiB, xác thực header và yêu cầu tối thiểu 1.000 dòng, ghi file tạm rồi atomic replace.
- `.gitignore` loại CSV cache khỏi source control.
- Không có XLSX/PDF/tên công ty/địa chỉ khách hàng nào được gửi tới nguồn dữ liệu.

## Logic chuẩn hóa

1. Chuẩn hóa Unicode, dấu tiếng Việt, chữ hoa/thường, dấu câu và khoảng trắng; hỗ trợ địa danh viết liền như `BinhDuong`.
2. Phát hiện một trong các tên tỉnh/thành cũ hoặc hiện hành và quy về canonical current region.
3. Tìm xã/phường cũ bằng tên, tỉnh cũ và quận/huyện cũ khi được ghi trong địa chỉ.
4. Nếu một đơn vị cũ có một đích mới duy nhất trong bối cảnh, thay tên xã/phường cũ và bỏ quận/huyện cũ khỏi chuỗi chuẩn hóa.
5. Nếu một đơn vị cũ có nhiều đích mới, không chọn tùy ý; trả trạng thái ambiguous để matcher giữ REVIEW.
6. Nếu địa chỉ đã dùng xã/phường mới, giữ tên hiện hành và chuẩn hóa tỉnh/thành.
7. Dùng cùng resolver cho cả Excel và PDF trước khi so sánh địa chỉ.

## Logic chọn PDF

- Map tên file PDF cũ/mới về canonical region.
- Với địa chỉ nêu rõ địa danh cũ, ưu tiên tên file có alias trùng địa danh đó (ví dụ địa chỉ Bình Dương + `BinhDuong.pdf`).
- Nếu file theo địa danh cũ không có, fallback sang file canonical (ví dụ `TPHCM.pdf`).
- Nếu các dòng cùng canonical region nhưng chọn tên PDF khác nhau, route group phải tách riêng để không dò chéo.

## Giới hạn quan trọng

- Nếu một xã/phường cũ được chia thành nhiều xã/phường mới, bản crosswalk chỉ liệt kê các đích và phạm vi, không có tọa độ địa chỉ từng số nhà. Một địa chỉ chỉ ghi xã/phường cũ không đủ để xác định phần nào; phần mềm không thể tự suy ra an toàn nếu không có thêm dữ liệu đường/số nhà hoặc polygon/geocoding đáng tin cậy.
- Địa chỉ chỉ có tỉnh/thành không đủ xác minh một cơ sở; địa chỉ chỉ có tên quận/huyện cũ có thể không đủ xác định xã/phường mới.
- Nếu tải crosswalk thất bại, resolver dùng bảng cấp tỉnh tĩnh và cảnh báo. Những địa chỉ phụ thuộc chuyển đổi cấp xã có thể về REVIEW/NO_PDF_ROUTE.
