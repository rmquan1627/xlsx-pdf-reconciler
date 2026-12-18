# Giai đoạn 0 — Khảo sát và mapping

**Trạng thái:** khảo sát cấu trúc đã hoàn tất; mapping nghiệp vụ còn chờ xác nhận.

## 1. File đã kiểm tra

- 1 workbook XLSX: `14-12-2026 15-30-danhsachkhachhang-fAfNgQ6nFl.xlsx`.
- 9 PDF: Vĩnh Long, Quảng Ngãi, Gia Lai, Khánh Hòa, Đồng Nai, Tây Ninh, Cần Thơ, Hưng Yên, TP.HCM.
- Đã đọc toàn bộ đặc tả gốc gồm 444 dòng.
- Không tìm thấy thư mục project có sẵn trong `/mnt/data`; tạo project mới riêng tại `xlsx-pdf-reconciler/`.

## 2. Workbook Excel

- Sheet quan sát được: `Khách hàng`.
- Dòng tiêu đề quan sát: dòng 1.
- 212 dòng dữ liệu do pandas đọc được; không gồm header.
- Có 179 dòng có `Tên khách hàng`; tên không trùng chính xác trong tập này.
- Có 33 dòng thiếu `Tên khách hàng`: 32 dòng còn dữ liệu liên hệ và 1 dòng trống.
- 9 cột:
  1. `Tên khách hàng`
  2. `Địa chỉ`
  3. `Ngành kinh doanh`
  4. `Người phụ trách`
  5. `Liên hệ lần cuối`
  6. `Trao đổi gần nhất`
  7. `Người liên hệ chính`
  8. `Điện thoại người liên hệ chính`
  9. `Email người liên hệ chính`
- Không thấy cột mã số thuế trong header đã đọc.

Các dòng thiếu tên khách hàng không bị xem như dòng rác; chúng được giữ lại và đưa vào `REVIEW` để người dùng quyết định.

## 3. PDF và cấu trúc trang

| File | Trang | Loại lớp text | Tên bảng quan sát |
|---|---:|---|---|
| Vĩnh Long.pdf | 6 | Text | Tên cơ sở |
| QuảngNgãi.pdf | 8 | Text | Tên cơ sở |
| GiaLai.pdf | 6 | Text | Tên cơ sở |
| KhánhHòa.pdf | 8 | Text | Tên cơ sở |
| ĐồngNai.pdf | 33 | Text | Tên cơ sở |
| TâyNinh.pdf | 26 | Scan | Tên doanh nghiệp (quan sát trên trang phụ lục) |
| CầnThơ.pdf | 9 | Scan | Tên doanh nghiệp (quan sát trên trang phụ lục) |
| HưngYên.pdf | 12 | Text | Tên đơn vị |
| TPHCM.pdf | 28 | Text | Tên doanh nghiệp |

Tổng cộng 136 trang. 7 PDF có text native; Tây Ninh và Cần Thơ là image-only trong lớp text PyMuPDF.

Đã kiểm tra trực quan trang phụ lục scan mẫu (trang 3 của Tây Ninh và Cần Thơ). Bảng bị xoay ngang; OCR cần có lựa chọn xoay ảnh và phải lưu confidence. Thử nghiệm trực quan cho thấy xoay 270° cho text OCR dễ đọc hơn 90° trên trang Tây Ninh mẫu. Tesseract trong sandbox có binary và language pack `vie`, `eng`; lần smoke test qua `TesseractOCRService` ở 96 DPI / 270° trả về 256 từ với mean confidence xấp xỉ 0,785, nhưng vẫn có nhiều lỗi ký tự. Đây chỉ xác nhận adapter chạy được, chưa đủ để xác nhận độ chính xác bảng.

Các phụ lục text-native có header khác nhau nhưng đều có cột tên và địa chỉ. `pdfplumber` trích được bảng trên các trang mẫu; một số trang có nhiều bảng fragment hoặc header nhiều cột merge.

## 4. Mapping ứng viên

| Logic | Excel | PDF | Độ chắc chắn |
|---|---|---|---|
| `company_name` | `Tên khách hàng` | `Tên cơ sở`, `Tên đơn vị`, `Tên doanh nghiệp` | Ứng viên hợp lý; chưa xác nhận là khóa duy nhất |
| `address` | `Địa chỉ` | `Địa chỉ` | Ứng viên; cần thống nhất cách ghi địa giới/địa chỉ |
| `industry` | `Ngành kinh doanh` | `Ngành nghề SX, kinh doanh chính` | Chưa xác nhận tương đương |
| `sector` | Không có cột rõ tương ứng | `Lĩnh vực` | Không map |
| `energy_consumption` | Không có | Điện, dầu DO, than, FO, LPG... | Không map |
| `energy_toe` | Không có | Quy đổi TOE | Không map |

Không có tolerance số vì chưa có trường số tương ứng ở Excel. Không suy diễn cột ngành kinh doanh thành ngành nghề sản xuất.

## 5. Quy tắc an toàn cho prototype

1. Giữ tất cả raw values và source references.
2. Ghép khóa tên bằng exact normalized match; không dùng fuzzy để kết luận.
3. RapidFuzz chỉ hiển thị ứng viên `REVIEW`.
4. PDF scan OCR text ở cấp trang chưa đủ chứng minh quan hệ hàng/cột. Nếu không tái dựng được một dòng bảng rõ ràng, kết quả là `REVIEW` hoặc `OCR_LOW_CONF`, không phải `MATCH`.
5. Nếu một khóa xuất hiện nhiều lần trong PDF, gắn `REVIEW`.
6. Không tự xóa dòng Excel thiếu khóa.
7. Không tự so sánh năng lượng/TOE vì Excel không có trường tương ứng.
8. Không chọn tỉnh hoặc PDF tương ứng chỉ dựa vào suy đoán từ địa chỉ; phạm vi kết hợp nhiều PDF phải được xác nhận.

## 6. Thông tin nghiệp vụ còn mở

- Có dùng 9 PDF cùng lúc như một tập dữ liệu hợp nhất hay lọc PDF theo tỉnh/địa giới trước khi ghép?
- Khóa ghép chính có phải tên doanh nghiệp chính xác, hay doanh nghiệp + địa chỉ?
- Có muốn đối chiếu địa chỉ, và có chấp nhận khác biệt do đổi tên xã/phường, tỉnh/thành hay không?
- Có cần đối chiếu ngành kinh doanh không?
- Có cần đưa các dòng chỉ tồn tại trong PDF vào báo cáo không?

**Kết luận Giai đoạn 0:** Có thể dựng engine theo mapping candidate `Tên khách hàng` ↔ tên cơ sở và `Địa chỉ` ↔ địa chỉ, nhưng chưa thể tuyên bố mapping cuối cùng hoặc độ chính xác nghiệp vụ đã được xác nhận.
