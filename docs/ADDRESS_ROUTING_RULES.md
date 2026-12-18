# Quy tắc nghiệp vụ — Tự chuẩn hóa địa chỉ cũ/mới và xác minh tên + địa chỉ

**Trạng thái:** ĐÃ ĐƯỢC NGƯỜI DÙNG XÁC NHẬN — Phương án A (2026-12-17), mở rộng tự động hóa địa giới (2026-12-17).

## Quy trình bắt buộc

1. Import một XLSX nguồn.
2. Chọn Sheet và xác nhận cột tên công ty cùng cột địa chỉ công ty.
3. Tải nhiều PDF địa phương; không nhập route map thủ công.
4. Resolver tự nhận diện địa danh cũ/mới và chuẩn hóa địa chỉ.
5. Nếu địa chỉ thiếu tỉnh/thành, fallback suy luận địa bàn từ quận/huyện cũ và clue khu công nghiệp/khu kinh tế đặc trưng trong chính địa chỉ; không dùng tên công ty để đoán.
6. Tự định tuyến từng dòng Excel tới PDF phù hợp; ưu tiên file có tên địa danh cũ nếu có, nếu không fallback PDF địa bàn mới.
6. Chỉ đọc PDF đã định tuyến cho dòng/nhóm dòng đó.
7. Tìm tên công ty; fuzzy chỉ gợi ý.
8. Đối chiếu địa chỉ PDF để xác minh đúng cơ sở.
9. Xuất workbook mới giữ dữ liệu gốc, bổ sung kết quả trên Sheet nguồn và Sheet `Tổng hợp đối chiếu`.

## Dữ liệu hành chính

- Tỉnh/thành cũ → 34 đơn vị cấp tỉnh hiện hành được ánh xạ tĩnh trong `src/admin_address.py`. Nhãn hiện hành gồm Thành phố Đồng Nai (30/04/2026), Thành phố Quảng Ninh (01/09/2026), Thành phố Bắc Ninh (20/09/2026); tên tỉnh cũ vẫn là alias để đọc địa chỉ/PDF cũ.
- Xã/phường cũ → mới sử dụng CSV tham chiếu `xa-cu-moi.csv` được tải tự động lần đầu và cache local. Dataset có trường `pham_vi`, bao gồm các trường hợp một phần/phần còn lại.
- File XLSX/PDF người dùng không được gửi ra ngoài. Chỉ dữ liệu tham chiếu địa giới công khai được tải.
- Nếu CSV không tải được, ứng dụng vẫn dùng ánh xạ cấp tỉnh nhưng cảnh báo rằng chuyển đổi xã/phường có thể thiếu.

## Quy tắc chọn PDF

- Tên PDF có thể dùng tên tỉnh/thành cũ hoặc mới; cả hai được map về cùng địa bàn hiện hành.
- Nếu địa chỉ ghi rõ địa danh cũ và có PDF đặt theo đúng địa danh cũ, ưu tiên PDF đó.
- Nếu không có PDF theo tên cũ, dùng PDF của tỉnh/thành hiện hành.
- Nếu Excel có cả địa chỉ cũ và mới cùng thuộc một tỉnh/thành hiện hành nhưng các dòng chọn PDF khác nhau, tách thành route group riêng. Không gộp hai lựa chọn để một dòng bị dò chéo sang file không đúng.
- Nếu một PDF filename chứa nhiều tỉnh/thành khác nhau, không tự dùng file đó làm một route đơn.
- Nếu tên PDF không chứa địa danh nhận diện được, hoặc địa chỉ không đủ xác định tỉnh/thành sau fallback quận/huyện/khu công nghiệp, giữ `NO_PDF_ROUTE`; không hỏi người dùng nhập mapping thủ công và không tự dò toàn bộ PDF.
- Fallback khu công nghiệp chỉ chạy khi địa chỉ không có tỉnh/thành được nhận diện. Khi địa chỉ có tỉnh/thành rõ, địa danh cuối địa chỉ luôn có ưu tiên.
- Clue tên khu công nghiệp phải đủ đặc trưng; các tên chung (ví dụ KCN Tam Hiệp, KCN Hòa Bình) cần thêm ngữ cảnh xã/huyện. Nếu nhiều clue trỏ các tỉnh khác nhau, giữ `AMBIGUOUS_REGION`.

## Quy tắc khi địa chỉ cũ bị chia tách

- Đơn vị cũ có đúng một đơn vị mới đích, `pham_vi` ghi rõ `toàn bộ`, và bối cảnh địa chỉ đủ khớp: tự quy đổi. Tên biến thể trong `ten_danh_muc_cu` cũng được dùng để nhận diện cách viết cũ.
- Đơn vị cũ ánh xạ tới nhiều đơn vị mới, hoặc chỉ có phạm vi `một phần`/`phần còn lại` mà không chứng minh là toàn bộ: `REVIEW`, không đoán. Địa chỉ đường/số nhà chỉ tự phân giải được khi có dữ liệu crosswalk xác định tương ứng; ứng dụng không tự suy đoán ranh giới địa lý.
- Chỉ có tên tỉnh/thành mà không có chi tiết cơ sở: không đủ bằng chứng để xác nhận `KHỚP`.
- Khi cả hai địa chỉ chỉ có cùng tỉnh/thành mà không có phần địa chỉ cơ sở, kết quả xác minh địa chỉ là `REVIEW`.
- Khi cùng tỉnh/thành, có thông tin đường/số nhà cụ thể và phần còn lại khác rõ ràng, có thể kết luận `MISMATCH`; nếu phần khác là xã/phường/quận/huyện chưa được crosswalk giải quyết, giữ `REVIEW`.

## Quy tắc đối chiếu

- Cặp tên + địa chỉ là khóa nghiệp vụ; địa chỉ trước hết là khóa định tuyến, sau đó là trường xác minh.
- Tên phải exact-match sau chuẩn hóa để được xác nhận tự động.
- Fuzzy tên chỉ tạo gợi ý `CẦN KIỂM TRA`, không tự xác nhận.
- Tên chính xác nhưng địa chỉ khác: `MISMATCH` (hiển thị `KHÁC DỮ LIỆU`) nếu chênh lệch là chi tiết địa chỉ rõ ràng; thay đổi địa giới chưa giải quyết duy nhất là `REVIEW`.
- Nhiều bản ghi cùng tên: chỉ dùng địa chỉ đã chuẩn hóa xác nhận được duy nhất mới phân biệt; nếu không thì `REVIEW`.
- OCR/text/table lỗi hoặc chưa trích xuất cấu trúc đầy đủ: giữ `REVIEW`/`OCR_LOW_CONF`/`PARSE_ERROR`, không suy ra missing.
- Chỉ PDF đã định tuyến được đọc. Không search các PDF không liên quan.

## Trạng thái và nguồn

- `NO_PDF_ROUTE` → `CHƯA XÁC ĐỊNH PDF`.
- `MISSING_IN_PDF` chỉ dùng khi PDF đã được xử lý đủ tin cậy và không tìm thấy tên.
- `REVIEW` dùng cho mapping xã/phường mơ hồ, tên fuzzy, địa chỉ thiếu/mơ hồ hoặc nhiều ứng viên.
- Từng kết quả giữ file, trang, extraction method, OCR confidence, góc xoay và trạng thái lật nếu có.
