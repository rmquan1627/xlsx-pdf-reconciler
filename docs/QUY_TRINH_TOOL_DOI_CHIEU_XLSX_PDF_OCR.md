# Đặc tả dự án: Tool đối chiếu dữ liệu XLSX với PDF (có OCR)

> **Mục đích tài liệu:** Dùng làm brief/prompt cho một AI lập trình (Claude Code, Cursor, Codex hoặc AI agent tương đương) để xây dựng công cụ đọc dữ liệu từ Excel, trích xuất dữ liệu trong PDF, đối chiếu hai nguồn và xuất báo cáo sai lệch.
>
> **Phạm vi ban đầu:** MVP chạy local trên máy tính, có giao diện đơn giản, ưu tiên xử lý chính xác và có thể truy ngược nguồn dữ liệu. Chưa giả định một loại chứng từ hay bộ trường dữ liệu cố định; cần thiết kế cấu hình ánh xạ trường để thích nghi với các mẫu tài liệu khác nhau.

---

## 1. Mục tiêu sản phẩm

Xây dựng một công cụ cho phép người dùng:

1. Tải lên một file Excel (`.xlsx`) làm nguồn dữ liệu chuẩn.
2. Tải lên một hoặc nhiều file PDF cần kiểm tra.
3. Tự đọc PDF có văn bản số; tự chuyển sang OCR đối với trang PDF dạng ảnh scan hoặc không trích xuất được văn bản đáng tin cậy.
4. Chuẩn hóa dữ liệu từ hai nguồn để có thể so sánh dù cách định dạng khác nhau.
5. Đối chiếu theo khóa định danh và các trường được cấu hình.
6. Hiển thị dữ liệu trùng khớp, sai lệch, thiếu dữ liệu hoặc trường hợp cần con người kiểm tra.
7. Xuất báo cáo Excel, trong đó có kết quả, giá trị ở từng nguồn và vị trí tìm thấy dữ liệu.

### Nguyên tắc quan trọng

- **Không để AI/LLM tự phán đoán thay cho quy tắc đối chiếu.** Dùng quy tắc xác định bằng Python cho các phép so sánh quan trọng.
- **Không tự động coi kết quả fuzzy matching là đúng.** So khớp gần đúng chỉ nên đề xuất ứng viên và gắn trạng thái `REVIEW` để người dùng xác nhận.
- **Luôn giữ nguồn gốc dữ liệu:** tên file, sheet và dòng/cột Excel; tên PDF, số trang và vùng trích xuất nếu xác định được.
- **OCR không đồng nghĩa với dữ liệu chính xác.** Cần lưu confidence score (nếu engine cung cấp), đánh dấu kết quả confidence thấp và cho phép kiểm tra thủ công.
- **Không ghi đè file gốc.** File đầu vào chỉ được đọc; báo cáo được lưu thành file mới.

---

## 2. Phạm vi chức năng

### 2.1. Chức năng MVP bắt buộc

| Mã | Chức năng | Mô tả |
|---|---|---|
| F01 | Tải file | Nhận 1 file XLSX và 1 hoặc nhiều PDF; kiểm tra định dạng, kích thước và file lỗi. |
| F02 | Đọc Excel | Liệt kê sheet, đọc tiêu đề, dòng dữ liệu và cho phép chọn sheet cần đối chiếu. |
| F03 | Đọc PDF | Trích xuất text trực tiếp trước; xác định trang cần OCR. |
| F04 | OCR | OCR trang scan/ảnh; giữ nội dung nhận diện và confidence nếu có. |
| F05 | Ánh xạ trường | Cho phép người dùng chọn cột Excel tương ứng với trường cần tìm trong PDF. |
| F06 | Chuẩn hóa | Chuẩn hóa khoảng trắng, chữ hoa/thường, ngày tháng, số, tiền tệ, phần trăm và đơn vị theo cấu hình. |
| F07 | Đối chiếu | So sánh theo khóa định danh và trường dữ liệu đã chọn. |
| F08 | Phân loại | Gắn trạng thái khớp, sai lệch, thiếu, mơ hồ hoặc OCR confidence thấp. |
| F09 | Xem kết quả | Có bảng tổng quan và bộ lọc theo trạng thái. |
| F10 | Xuất báo cáo | Xuất Excel gồm Summary, Details và nguồn tham chiếu. |
| F11 | Xử lý lỗi | Báo lỗi dễ hiểu; không làm ứng dụng dừng đột ngột khi một file/trang bị lỗi. |

### 2.2. Chưa đưa vào MVP (để giai đoạn sau)

- Tự động nhận diện mọi loại biểu mẫu/chứng từ mà không cần cấu hình.
- Tự học quy tắc từ lịch sử người dùng xác nhận.
- Đăng nhập, phân quyền nhiều người dùng, cơ sở dữ liệu tập trung.
- Xử lý hàng nghìn file đồng thời hoặc chạy trên cloud.
- Tự động gửi email/Zalo hoặc tích hợp ERP/CRM.
- Dùng LLM để đọc hiểu ngữ nghĩa tài liệu phức tạp. Chỉ cân nhắc khi quy tắc trích xuất truyền thống không đủ.

---

## 3. Công nghệ đề xuất

| Thành phần | Công nghệ | Vai trò |
|---|---|---|
| Ngôn ngữ | Python 3.11+ | Ngôn ngữ chính. |
| Giao diện | Streamlit | Giao diện local để tải file, chọn sheet, ánh xạ trường và xem kết quả. |
| Xử lý bảng tính | pandas + openpyxl | Đọc XLSX, xử lý dữ liệu và tạo báo cáo XLSX. |
| Đọc PDF | PyMuPDF (`fitz`) | Đọc thông tin trang, trích xuất text và tọa độ từ PDF có văn bản. |
| Trích xuất bảng PDF | pdfplumber (chỉ dùng khi cần) | Hỗ trợ bảng trong PDF dạng số; cần kiểm thử theo mẫu thực tế. |
| OCR | PaddleOCR (ưu tiên thử nghiệm) | Nhận diện chữ trong trang PDF scan/ảnh. |
| OCR dự phòng | Tesseract | Phương án thay thế nhẹ hơn trong một số môi trường; cần cài riêng binary và language pack. |
| So khớp chuỗi gần đúng | RapidFuzz | Gợi ý ứng viên tương tự; không tự quyết định khớp chính thức. |
| Kiểm thử | pytest | Unit test và integration test. |
| Quản lý môi trường | `venv` + `requirements.txt` | Cài đặt và tái tạo môi trường. |

### Lựa chọn công nghệ cần được xác nhận khi bắt đầu

- Thử PaddleOCR trên máy mục tiêu, đặc biệt khả năng cài đặt và tốc độ trên Windows. Nếu cài đặt hoặc hiệu năng không phù hợp, đánh giá Tesseract hoặc một OCR engine khác.
- Không bắt buộc dùng cả PaddleOCR và Tesseract trong MVP. Thiết kế `OCRService` để có thể thay engine mà không sửa logic đối chiếu.
- Không cần API key hoặc dịch vụ cloud trong MVP; ưu tiên xử lý dữ liệu local để hạn chế việc gửi tài liệu doanh nghiệp ra bên ngoài.
- Phiên bản thư viện phải được kiểm tra tương thích tại thời điểm triển khai và được khóa phiên bản sau khi chạy ổn định.

---

## 4. Kiến trúc và luồng xử lý

```text
┌─────────────────────┐       ┌────────────────────────┐
│ Excel (.xlsx)       │       │ PDF (một hoặc nhiều)   │
└──────────┬──────────┘       └────────────┬───────────┘
           │                               │
           ▼                               ▼
┌─────────────────────┐       ┌────────────────────────┐
│ Excel Reader        │       │ PDF Processor          │
│ - Chọn sheet        │       │ - Đọc text trực tiếp   │
│ - Đọc dòng/cột      │       │ - Kiểm tra từng trang  │
└──────────┬──────────┘       └────────────┬───────────┘
           │                               │
           │                    Text đủ? ───┤
           │                         │     │
           │                    Không│     │Có
           │                         ▼     │
           │                ┌──────────────────────┐
           │                │ OCR Engine           │
           │                │ - Nhận diện chữ      │
           │                │ - Confidence         │
           │                └──────────┬───────────┘
           │                           │
           ▼                           ▼
┌────────────────────────────────────────────────────┐
│ Data Normalization                                 │
│ - Chuẩn hóa text, số, ngày tháng, tiền tệ, đơn vị  │
│ - Lưu nguồn gốc và vị trí dữ liệu                  │
└──────────────────────────┬─────────────────────────┘
                           ▼
┌────────────────────────────────────────────────────┐
│ Field Mapping + Matching                            │
│ - Chọn khóa định danh                               │
│ - Đối chiếu từng trường                             │
│ - Fuzzy matching chỉ để gợi ý                       │
└──────────────────────────┬─────────────────────────┘
                           ▼
┌────────────────────────────────────────────────────┐
│ Result Classifier                                   │
│ MATCH / MISMATCH / MISSING / REVIEW / OCR_LOW_CONF  │
└──────────────────────────┬─────────────────────────┘
                           ▼
┌────────────────────────────────────────────────────┐
│ Streamlit UI + Excel Report                         │
│ - Tổng quan                                         │
│ - Chi tiết sai lệch và nguồn                        │
│ - Xuất XLSX                                         │
└────────────────────────────────────────────────────┘
```

### Cấu trúc thư mục tham khảo

```text
xlsx-pdf-reconciler/
├── app.py                      # Điểm chạy Streamlit
├── requirements.txt
├── README.md
├── config/
│   └── default_mapping.json    # Cấu hình ánh xạ mẫu (nếu cần)
├── src/
│   ├── excel_reader.py         # Đọc XLSX
│   ├── pdf_reader.py           # Đọc text và thông tin PDF
│   ├── ocr_service.py          # OCR adapter
│   ├── extractor.py            # Trích xuất trường từ nội dung PDF
│   ├── normalizer.py           # Chuẩn hóa dữ liệu
│   ├── matcher.py              # Logic đối chiếu
│   ├── result_classifier.py    # Phân loại kết quả
│   ├── report_generator.py     # Xuất báo cáo Excel
│   └── models.py               # Kiểu dữ liệu/model dùng chung
├── tests/
│   ├── test_normalizer.py
│   ├── test_matcher.py
│   ├── test_excel_reader.py
│   ├── test_pdf_reader.py
│   └── fixtures/               # File mẫu đã được phép dùng để test
└── output/                     # Báo cáo xuất ra (không đưa file nhạy cảm vào Git)
```

AI lập trình có thể điều chỉnh cấu trúc nếu có lý do kỹ thuật, nhưng cần giữ các module tách biệt và dễ kiểm thử.

---

## 5. Quy trình nghiệp vụ chi tiết

### Bước 1 — Nạp và kiểm tra file

- Người dùng tải một file XLSX và một hoặc nhiều PDF.
- Kiểm tra phần mở rộng, khả năng mở file và file có dữ liệu hay không.
- Hiển thị tên file, dung lượng và thông báo lỗi tương ứng.
- Không thực thi macro hoặc nội dung nhúng từ file đầu vào.

### Bước 2 — Đọc Excel

- Liệt kê các sheet có trong workbook.
- Cho phép người dùng chọn sheet và dòng tiêu đề nếu không nằm ở dòng đầu tiên.
- Hiển thị preview một số dòng để kiểm tra.
- Giữ lại số dòng Excel gốc để truy ngược kết quả.
- Xử lý ô trống, ô gộp, công thức và định dạng dữ liệu một cách rõ ràng. Không tự suy đoán giá trị công thức nếu workbook không có cached value; cần cảnh báo người dùng trong trường hợp này.

### Bước 3 — Đọc PDF và quyết định OCR

Với từng PDF và từng trang:

1. Dùng PyMuPDF thử trích xuất text trực tiếp.
2. Kiểm tra lượng text và dấu hiệu chất lượng thấp (ví dụ trang gần như không có text, text lỗi hoặc chỉ có ký tự rời rạc).
3. Nếu text đủ dùng, giữ kết quả trích xuất trực tiếp.
4. Nếu không đủ, render trang thành ảnh ở độ phân giải phù hợp rồi đưa qua OCR.
5. Lưu kết quả theo trang, gồm nội dung text, engine và confidence nếu có.
6. Không chạy OCR toàn bộ tài liệu một cách mặc định nếu trang đã có text tốt; tránh tăng thời gian xử lý không cần thiết.

Ngưỡng quyết định OCR phải có thể cấu hình và được kiểm thử trên PDF mẫu. Không xem một ngưỡng ký tự cố định là đúng với mọi tài liệu.

### Bước 4 — Ánh xạ trường dữ liệu

- Cho phép người dùng chọn cột Excel tương ứng với trường cần kiểm tra.
- Cho phép khai báo tên trường mong muốn trong PDF, từ khóa/nhãn gần trường đó hoặc quy tắc trích xuất.
- Cho phép chọn khóa định danh để biết dòng Excel nào tương ứng với thông tin trong PDF (ví dụ mã hồ sơ, số hợp đồng hoặc mã khách hàng — chỉ là ví dụ, không mặc định bắt buộc).
- Nếu chưa xác định được trường hoặc khóa, yêu cầu người dùng cấu hình; không tự ghép tùy tiện.

### Bước 5 — Chuẩn hóa dữ liệu

Các kiểu chuẩn hóa cần hỗ trợ:

- Chuỗi: loại bỏ khoảng trắng thừa, chuẩn hóa Unicode, có tùy chọn không phân biệt hoa/thường.
- Số: xử lý dấu phân cách hàng nghìn và dấu thập phân theo locale; phân biệt `1.234,56` với `1,234.56` theo cấu hình.
- Tiền tệ: không tự bỏ đơn vị tiền tệ nếu chưa biết đơn vị; lưu giá trị số và đơn vị riêng khi có thể.
- Ngày tháng: chuẩn hóa về định dạng nội bộ thống nhất sau khi biết định dạng nguồn; tránh diễn giải nhầm `03/04/2026`.
- Phần trăm: chuẩn hóa giá trị và đơn vị `%`.
- Đơn vị đo: chỉ quy đổi khi người dùng cấu hình rõ quy tắc quy đổi.
- Giá trị thiếu: phân biệt ô trống, số 0, chuỗi `-`, `N/A` và giá trị không đọc được.

Phải giữ cả **giá trị gốc** và **giá trị đã chuẩn hóa** để người dùng đối chiếu.

### Bước 6 — Ghép bản ghi và so sánh

Ưu tiên theo thứ tự:

1. Khóa định danh chính xác sau chuẩn hóa.
2. Khóa ghép từ nhiều trường nếu người dùng cấu hình.
3. Fuzzy matching chỉ dùng để gợi ý các bản ghi có khả năng tương ứng; phải đánh dấu `REVIEW`, không tự đánh dấu `MATCH`.

Sau khi ghép bản ghi, so sánh từng trường theo quy tắc kiểu dữ liệu:

- Text: so sánh chính xác sau chuẩn hóa.
- Số/tiền: so sánh với sai số cho phép (tolerance) do người dùng cấu hình; mặc định nên là 0 nếu không có yêu cầu khác.
- Ngày: so sánh theo ngày đã chuẩn hóa.
- Phần trăm/đơn vị: kiểm tra cả trị số lẫn đơn vị.
- Thiếu ở một nguồn: phân loại riêng, không coi là khớp.

### Bước 7 — Phân loại và hiển thị

Các trạng thái đề xuất:

| Trạng thái | Ý nghĩa |
|---|---|
| `MATCH` | Giá trị hai nguồn khớp theo quy tắc đã cấu hình. |
| `MISMATCH` | Hai nguồn có giá trị nhưng khác nhau vượt tolerance. |
| `MISSING_IN_PDF` | Có dữ liệu ở Excel nhưng không tìm thấy trong PDF. |
| `MISSING_IN_XLSX` | Có dữ liệu trong PDF nhưng không có bản ghi tương ứng trong Excel (nếu phạm vi đối chiếu có kiểm tra chiều này). |
| `REVIEW` | Không đủ chắc chắn để tự kết luận, ví dụ ghép gần đúng hoặc trích xuất mơ hồ. |
| `OCR_LOW_CONF` | Kết quả OCR có confidence thấp hơn ngưỡng cấu hình. |
| `PARSE_ERROR` | Không đọc/trích xuất được dữ liệu do lỗi file hoặc cấu trúc. |

Nên có bộ lọc theo trạng thái, file PDF, sheet và trường dữ liệu.

### Bước 8 — Xuất báo cáo

File báo cáo `.xlsx` đề xuất có các sheet:

**1. Summary**
- Tên file đầu vào và thời điểm chạy.
- Tổng số bản ghi/trường đã kiểm tra.
- Số lượng và tỷ lệ `MATCH`, `MISMATCH`, `MISSING`, `REVIEW`, `OCR_LOW_CONF`, `PARSE_ERROR`.

**2. Details**
- Khóa định danh.
- Tên trường.
- Giá trị gốc trong Excel.
- Giá trị gốc trích xuất từ PDF.
- Giá trị chuẩn hóa hai bên.
- Kết quả đối chiếu.
- Sai lệch (nếu là số).
- Tên sheet và số dòng/cột Excel.
- Tên PDF và số trang.
- OCR engine/confidence nếu áp dụng.
- Ghi chú hoặc lý do cần review.

**3. Unmatched (nếu cần)**
- Bản ghi chỉ xuất hiện ở một phía hoặc chưa ghép được.

Báo cáo nên có bộ lọc, hàng tiêu đề cố định và định dạng dễ đọc. Không dùng màu sắc làm cách duy nhất để biểu đạt trạng thái; cần có nhãn text.

---

## 6. Các giai đoạn phát triển

Thời gian dưới đây là ước tính sơ bộ cho một lập trình viên có AI hỗ trợ, với mẫu XLSX/PDF tương đối ổn định. Tài liệu có bố cục phức tạp, bảng không chuẩn hoặc OCR khó có thể làm tăng thời gian đáng kể.

| Giai đoạn | Nội dung | Kết quả bàn giao | Ước tính |
|---|---|---|---:|
| 0. Khảo sát | Kiểm tra file mẫu, trường cần so sánh, khóa định danh, bố cục PDF và Excel. | Bảng mapping + quy tắc nghiệp vụ + bộ mẫu test. | 0,5 ngày |
| 1. Nền tảng | Tạo project, môi trường, Streamlit UI, upload file và kiểm tra đầu vào. | Ứng dụng khởi chạy được. | 0,5 ngày |
| 2. Excel/PDF Reader | Đọc sheet Excel; trích xuất text từ PDF số; lưu nguồn gốc dữ liệu. | Preview hai nguồn dữ liệu. | 0,5–1 ngày |
| 3. OCR | Phát hiện trang scan, render ảnh, chạy OCR, lưu confidence. | Đọc được PDF scan mẫu. | 0,5–1,5 ngày |
| 4. Chuẩn hóa/đối chiếu | Mapping, chuẩn hóa, ghép bản ghi, so sánh và phân loại. | Engine đối chiếu có unit test. | 1–2 ngày |
| 5. Báo cáo | Bảng kết quả trên UI và xuất Excel. | Báo cáo có thể sử dụng. | 0,5 ngày |
| 6. Kiểm thử/đóng gói | Kiểm thử file lỗi, tài liệu khó, hướng dẫn chạy và sửa lỗi. | MVP có README và test. | 0,5–1 ngày |

**Tổng tham khảo:** khoảng 3–7 ngày cho MVP với mẫu tài liệu đơn giản đến trung bình. Mốc 3–5 ngày chỉ phù hợp khi cấu trúc file rõ ràng và quy tắc đối chiếu đã được xác định. Phiên bản hỗ trợ nhiều mẫu tài liệu và quy trình review tốt hơn có thể cần 1–2 tuần hoặc lâu hơn.

### Lộ trình sau MVP

- **V1.1 — Cấu hình mẫu:** lưu mapping theo từng loại chứng từ; người dùng chọn mẫu thay vì cấu hình lại.
- **V1.2 — Review thủ công:** màn hình xác nhận bản ghi OCR/fuzzy chưa chắc chắn, lưu quyết định của người dùng.
- **V1.3 — Batch processing:** xử lý nhiều cặp tài liệu, thanh tiến trình, nhật ký và tải nhiều báo cáo.
- **V2 — Hỗ trợ tài liệu đa dạng:** bổ sung chiến lược trích xuất theo template, bảng phức tạp, nhiều ngôn ngữ; chỉ nghiên cứu LLM khi có bộ dữ liệu test chứng minh cần thiết.

---

## 7. Tiêu chí nghiệm thu MVP

MVP chỉ được xem là hoàn thành khi đáp ứng các tiêu chí sau:

1. Có thể khởi động ứng dụng theo hướng dẫn trong README.
2. Tải và đọc được file XLSX hợp lệ; người dùng chọn được sheet và vùng dữ liệu cần kiểm tra.
3. Đọc được PDF có text mà không cần OCR.
4. Phát hiện được trang PDF không có text đủ dùng và thử OCR trên trang đó.
5. Có thể ánh xạ cột Excel với trường trong PDF.
6. Có ít nhất một khóa định danh rõ ràng để ghép bản ghi.
7. Chuẩn hóa đúng các trường đã chọn trong bộ test, đặc biệt là số, ngày tháng và tiền tệ theo cấu hình.
8. Không tự động đánh dấu `MATCH` cho kết quả fuzzy hoặc OCR không đủ tin cậy.
9. Mỗi kết quả đều truy ngược được về dòng Excel và trang PDF khi nguồn cho phép.
10. Xuất được báo cáo Excel với Summary và Details.
11. File đầu vào không bị chỉnh sửa.
12. Có test cho trường hợp khớp, sai lệch, thiếu dữ liệu, không ghép được, OCR thấp và file lỗi.
13. Không làm ứng dụng crash toàn bộ khi một trang PDF hoặc một file đầu vào bị lỗi; phải thông báo rõ lỗi.

### Bộ test tối thiểu cần chuẩn bị

- XLSX có dữ liệu chuẩn + PDF text có dữ liệu khớp.
- XLSX + PDF có một số trường bị sai lệch.
- PDF thiếu một trường hoặc một bản ghi.
- PDF scan cần OCR.
- PDF text và scan trộn lẫn giữa các trang.
- Số tiền có dấu phân cách khác nhau.
- Ngày tháng có định dạng dễ gây nhầm lẫn.
- Tên/định danh gần giống nhau để kiểm tra fuzzy matching không tự kết luận.
- File hỏng, file trống hoặc file không đúng định dạng.

---

## 8. Yêu cầu về độ tin cậy và bảo mật

- Xử lý local là mặc định; không upload tài liệu lên API bên ngoài khi chưa có sự cho phép rõ ràng.
- Không ghi nội dung chứng từ, thông tin cá nhân hoặc dữ liệu nhạy cảm vào log mặc định.
- Thư mục `output/` và file mẫu có dữ liệu thật phải được loại khỏi Git bằng `.gitignore`.
- Giới hạn kích thước và số trang PDF có thể cấu hình để tránh tiêu tốn RAM quá mức.
- Có xử lý timeout/lỗi OCR và thông báo cho người dùng.
- Không tự động xóa file gốc hoặc báo cáo cũ.
- Nếu dùng dữ liệu thực tế để kiểm thử, cần được phép sử dụng và nên ẩn thông tin nhạy cảm.
- Ghi lại phiên bản thư viện và OCR engine để có thể tái hiện kết quả.

---

## 9. Hướng dẫn prompt cho AI lập trình

### Prompt khởi động — dán cho AI agent

```text
Bạn là Senior Python Engineer. Hãy xây dựng một ứng dụng local có tên
"XLSX-PDF Reconciler" để đối chiếu dữ liệu từ file Excel (.xlsx) với một
hoặc nhiều file PDF, bao gồm PDF scan cần OCR.

Hãy đọc toàn bộ tài liệu đặc tả trong file
QUY_TRINH_TOOL_DOI_CHIEU_XLSX_PDF_OCR.md trước khi lập trình.

Mục tiêu:
- Giao diện bằng Streamlit.
- Python 3.11+.
- Đọc Excel bằng pandas/openpyxl.
- Đọc PDF text bằng PyMuPDF.
- OCR trang scan thông qua một OCRService có thể thay engine; ưu tiên thử
  PaddleOCR và đánh giá khả năng cài đặt trên môi trường hiện tại.
- Có thể dùng pdfplumber nếu cần trích xuất bảng.
- Dùng RapidFuzz chỉ để gợi ý ghép bản ghi; không tự xác nhận kết quả fuzzy.
- Xuất báo cáo Excel bằng openpyxl.
- Có pytest cho các logic quan trọng.

Quy tắc làm việc:
1. Trước tiên kiểm tra môi trường, thư mục dự án, các file mẫu và cấu trúc
   tài liệu. Không xóa hoặc ghi đè file có sẵn khi chưa hiểu mục đích.
2. Nếu chưa có file XLSX/PDF mẫu, hãy tạo dữ liệu giả lập để phát triển,
   đồng thời ghi rõ các giả định. Không tự bịa ra quy tắc nghiệp vụ như tên
   cột, khóa định danh hoặc tolerance áp dụng cho dữ liệu thực tế.
3. Trình bày kế hoạch triển khai và cấu trúc thư mục trước khi thay đổi nhiều
   file. Sau đó triển khai từng giai đoạn nhỏ, chạy test sau mỗi giai đoạn.
4. Tách riêng Excel Reader, PDF Reader, OCR Service, Extractor, Normalizer,
   Matcher, Result Classifier và Report Generator.
5. Luôn giữ raw value, normalized value và source reference. Kết quả cần
   truy ngược được đến sheet/dòng Excel và file/trang PDF khi có thể.
6. Ưu tiên trích xuất text PDF trực tiếp; chỉ OCR trang không có text đủ dùng.
7. Kết quả OCR confidence thấp, mapping mơ hồ hoặc fuzzy match phải được
   gắn REVIEW/OCR_LOW_CONF; không được tự đánh dấu MATCH.
8. Không dùng LLM làm trọng tài so sánh số liệu. So sánh bằng quy tắc Python
   có thể kiểm thử và giải thích.
9. Không gửi dữ liệu ra ngoài máy tính. Không log thông tin chứng từ nhạy cảm.
10. Khi hoàn thành, cung cấp README hướng dẫn cài đặt/chạy, requirements.txt,
    ví dụ mapping, test và các giới hạn đã biết.

Bắt đầu bằng Giai đoạn 0: khảo sát file mẫu và xác định mapping. Nếu chưa có
file mẫu, hãy xây dựng khung ứng dụng và bộ dữ liệu giả lập, không giả vờ rằng
đã xác nhận được cấu trúc tài liệu thực tế.
```

### Prompt tiếp tục — dùng sau mỗi giai đoạn

```text
Tiếp tục dự án XLSX-PDF Reconciler từ trạng thái hiện tại.

Trước khi sửa code:
- Đọc README và tài liệu đặc tả.
- Kiểm tra các file đã tạo, test hiện tại và lỗi còn tồn tại.
- Tóm tắt ngắn phần đã hoàn thành và phần còn thiếu.

Chỉ thực hiện giai đoạn tiếp theo, không viết lại toàn bộ dự án nếu không cần.
Sau khi sửa:
- Chạy test liên quan.
- Báo cáo file đã thay đổi và kết quả test.
- Nêu rõ giả định, lỗi chưa xử lý và bước tiếp theo.
- Cập nhật README/tài liệu tiến độ để một AI khác có thể tiếp quản.
```

---

## 10. Thông tin cần xác định khi có file mẫu

Trước khi hoàn thiện logic nghiệp vụ, cần trả lời được:

- File Excel có những sheet nào? Sheet nào là nguồn chuẩn?
- Tiêu đề nằm ở dòng nào? Dòng nào bắt đầu dữ liệu?
- PDF là PDF text, scan hay kết hợp cả hai?
- PDF có một loại bố cục cố định hay nhiều mẫu khác nhau?
- Những trường nào bắt buộc đối chiếu?
- Trường nào là khóa định danh để ghép dòng Excel với nội dung PDF?
- Với số tiền/số lượng, sai số cho phép là bao nhiêu?
- Có cần kiểm tra dữ liệu thừa trong PDF mà Excel không có không?
- Một file Excel đối chiếu với một PDF hay nhiều PDF?
- Báo cáo cần định dạng/biểu mẫu riêng hay dùng mẫu chuẩn của tool?

**Không cần trả lời tất cả trước khi dựng prototype.** Tuy nhiên, cần có ít nhất một cặp file mẫu và danh sách trường cần kiểm tra trước khi tuyên bố logic đối chiếu đã sẵn sàng cho dữ liệu thực tế.

---

## 11. Định nghĩa hoàn thành

Sản phẩm không chỉ là một script đọc được Excel và PDF. Sản phẩm hoàn chỉnh ở mức MVP phải tạo được một quy trình lặp lại:

**Tải file → Đọc dữ liệu → OCR khi cần → Ánh xạ → Chuẩn hóa → Ghép bản ghi → Đối chiếu → Review trường hợp mơ hồ → Xuất báo cáo có dẫn nguồn.**

Ưu tiên số một là **đúng, giải thích được và truy vết được**; tốc độ và tự động hóa sâu sẽ được tối ưu sau khi kết quả đối chiếu trên bộ tài liệu mẫu đã đáng tin cậy.
