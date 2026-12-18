# XLSX-PDF Reconciler

Build hiện tại: `0.2.0` · `CLOSED_BETA` (Windows x64 Closed Beta release source). Ứng dụng local để đối chiếu **một workbook Excel khách hàng** với **nhiều PDF do người dùng cung cấp**. Địa chỉ trong Excel được tự động chuẩn hóa theo địa giới hành chính cũ/mới, dùng để chọn PDF phù hợp cho từng dòng; tên công ty được tìm trong đúng PDF đó; địa chỉ trong PDF tiếp tục được so sánh để xác minh đúng cơ sở.

> **Nghiệp vụ đã chốt (Phương án A):** XLSX → xác nhận Sheet/cột tên/cột địa chỉ → tự chuẩn hóa địa chỉ cũ/mới → tự chọn PDF → đọc text/OCR → tìm tên → so sánh địa chỉ → xuất XLSX tổng hợp. Không dùng Quyết định 42, không tra cứu danh sách doanh nghiệp trên Internet, không upload JSON, không dùng Human Review trong luồng vận hành. Không ghi đè workbook gốc.

## Cài đặt Windows cho người dùng cuối

Bản phát hành dành cho người dùng phổ thông là **một file cài đặt duy nhất** `XLSX-PDF-Reconciler-Closed-Beta-Setup-<version>.exe` (được tạo bởi Windows release workflow). Người dùng chỉ mở file Setup, bấm Next/Install rồi chạy ứng dụng từ Start Menu/Desktop. Không cần tự cài Python, pip, Streamlit hay Tesseract.

Bộ cài chứa Python runtime, toàn bộ thư viện ứng dụng, Tesseract OCR và model tiếng Việt/Anh/OSD. Dữ liệu địa giới công khai được đóng gói để lần đầu sử dụng không phải chờ tải crosswalk. XLSX/PDF của người dùng không nằm trong bộ cài và vẫn được xử lý local. **Lưu ý Windows Closed Beta 0.2.0:** build script hiện khóa Tesseract Windows 5.5.3.20260724 theo SHA-256; upstream đã có core 5.5.5 với các bản vá bảo mật. Trước khi phát hành rộng hơn, cần qualify bản Windows 5.5.5+ và chạy lại OCR regression (xem `docs/PRODUCTION_READINESS.md`).

**Trạng thái build:** mã nguồn và pipeline tạo installer nằm trong `packaging/windows/` và `.github/workflows/windows-release.yml`. Mở tab **Actions** → **Closed Beta Windows x64 Installer** → **Run workflow** để build trên Windows x64 runner. Workflow chạy test, đóng gói Setup.exe, tạo SHA-256 và lưu artifact trong 30 ngày. Vì repository đang Public, mã nguồn, lịch sử Actions, log và artifact có thể được người khác xem/tải; không đưa dữ liệu khách hàng hoặc tài liệu nội bộ lên đây.

### Chạy từ source (chỉ dành cho lập trình viên)

`RUN_APP.bat` là cách chạy source/dev, không phải cách phân phối cho người dùng phổ thông. Cách này yêu cầu Python 3.11+, cài `requirements.txt`, và Tesseract trên Windows nếu xử lý PDF scan. Mở `http://127.0.0.1:8504` sau khi launcher chạy.


## Giao diện và hướng dẫn lần đầu (UI baseline v1.3.0, preserved in Closed Beta 0.2.0)

- Giao diện được làm gọn với nền sáng trung tính, typography rõ ràng, màu xanh trầm và khoảng trắng dễ đọc.
- Lần mở ứng dụng đầu tiên hiển thị hướng dẫn 6 bước: chuẩn bị dữ liệu, xác nhận Excel, tải PDF, hiểu định tuyến tự động, chạy OCR/đối chiếu và tải kết quả.
- Có nút **Bỏ qua hướng dẫn**; lựa chọn hoàn tất/bỏ qua được lưu local trong thư mục dữ liệu người dùng (`onboarding_completed_v1`) để không hỏi lại ở các lần mở sau.
- Hướng dẫn chỉ giải thích luồng nghiệp vụ đã chốt; không thêm tra cứu Quyết định 42, JSON benchmark hoặc mapping PDF thủ công.
- Logic đối chiếu, định tuyến, OCR và xuất Excel không được thay đổi trong phase UI/UX này.

Bản đồ module sau lần tách đầu tiên: `docs/MODULE_MAP.md`; kế hoạch production: `docs/PRODUCTION_READINESS.md`; hướng dẫn build Closed Beta: `docs/CLOSED_BETA_RELEASE.md`; checklist UX: `docs/UI_UX_GUIDE.md`; mẫu tài liệu cấu trúc thư mục để trống: `docs/STRUCTURE_DOCUMENT_TEMPLATE.md` và `docs/XLSX_PDF_Reconciler_Folder_Structure_Blank.docx`.

## Quy trình sử dụng

### Bước 1 — Import và xác nhận Excel

Tải một file `.xlsx`, chọn Sheet, cột **Tên công ty** và cột **Địa chỉ công ty**. Ứng dụng gợi ý cột thường gặp, hiển thị preview; người vận hành xác nhận hai cột này trước khi xử lý PDF.

### Bước 2 — Tải các PDF

Tải nhiều PDF cùng lúc, gồm danh sách tỉnh/thành cũ hoặc mới. Tên file nên chứa tên địa bàn, ví dụ `TPHCM.pdf`, `BinhDuong.pdf`, `LongAn.pdf`, `TayNinh.pdf`, `CầnThơ.pdf`. Ứng dụng nhận diện tỉnh/thành trong tên file và trong nội dung địa chỉ Excel.

### Bước 3 — Tự động chuẩn hóa địa chỉ cũ/mới và định tuyến PDF

Phần mềm tự thực hiện, không yêu cầu người dùng nhập bảng ánh xạ. Resolver dùng chỉ mục tên địa bàn để tra cứu theo cụm từ trong địa chỉ, tránh quét tuần tự toàn bộ hơn 10.000 alias cho từng dòng Excel:

1. Chuẩn hóa chữ hoa/thường, dấu tiếng Việt, dấu câu và cách viết liền/viết tắt của địa danh.
2. Ánh xạ 63 tỉnh/thành cũ về 34 đơn vị cấp tỉnh hiện hành.
3. Tải và lưu cache bảng đối chiếu xã/phường cũ → mới khi chạy lần đầu; các lần sau đọc cache local.
4. **Chỉ khi địa chỉ không có tỉnh/thành được nhận diện**, tự suy luận bổ sung từ quận/huyện cũ và tên khu công nghiệp/khu kinh tế đặc trưng trong địa chỉ. Ví dụ `KCN Bàu Bàng` → TP.HCM (địa danh PDF cũ ưu tiên Bình Dương), `KCN Sông Mây, huyện Trảng Bom` → Đồng Nai, `KCN Tam Hiệp, huyện Núi Thành` → Đà Nẵng, `KKT Dung Quất` → Quảng Ngãi.
5. Suy luận dùng địa chỉ, tên khu nhà máy và crosswalk địa giới; **không dùng tên công ty** để đoán tỉnh. Các tên khu công nghiệp chung phải có ngữ cảnh xã/huyện. Nếu bằng chứng chỉ tới nhiều tỉnh/thành, giữ `CẦN KIỂM TRA`.
6. Nếu địa chỉ đã có tỉnh/thành rõ ràng, địa danh đó luôn được ưu tiên; fallback khu công nghiệp không được ghi đè tỉnh/thành đã có.
7. Tự chọn PDF khớp địa danh ghi trong địa chỉ hoặc địa danh cơ sở suy luận được. Nếu không có file mang tên địa danh cũ, fallback sang PDF của địa bàn hiện hành.
8. Tách các nhóm có lựa chọn PDF khác nhau để một dòng địa chỉ cũ không bị dò nhầm sang PDF dành cho địa chỉ mới (và ngược lại).

Ví dụ khi bạn tải cả `BinhDuong.pdf` và `TPHCM.pdf`:

| Địa chỉ Excel | PDF được ưu tiên |
|---|---|
| KCN Sóng Thần, Bình Dương | `BinhDuong.pdf` |
| Đường 3/2, TP.HCM | `TPHCM.pdf` |
| KCN Phước Đông, Long An | `LongAn.pdf` nếu có; nếu không thì `TayNinh.pdf` |
| Thành phố Quy Nhơn, Bình Định | `BinhDinh.pdf` nếu có; nếu không thì PDF Gia Lai |

Nếu PDF có tên vùng chứa nhiều tỉnh/thành khác nhau, phần mềm không tự coi đó là một tuyến duy nhất. Nếu địa chỉ thiếu dữ liệu, có nhiều tỉnh/thành, tên khu công nghiệp chưa có trong danh mục fallback hoặc một xã/phường cũ đã chia thành nhiều đơn vị mới mà địa chỉ đường/số nhà không đủ để xác định phần nào, dòng được giữ ở `CHƯA XÁC ĐỊNH PDF` hoặc `CẦN KIỂM TRA`; phần mềm không đoán. Xem `docs/ADDRESS_INFERENCE_FALLBACK.md` để biết các clue khu công nghiệp đã tích hợp và giới hạn.

### Bước 4 — Đọc PDF và OCR

- Ưu tiên đọc text trực tiếp bằng PyMuPDF; dùng pdfplumber để trích bảng khi phù hợp.
- Chỉ OCR trang scan/không có text đủ dùng.
- Tesseract OSD dò hướng riêng từng trang; nếu cần, thử các góc dự phòng và lật ngang.
- Dựng bảng OCR từ lưới và bounding boxes; giữ confidence, trang, góc xoay, trạng thái lật và vị trí hàng/cột.
- Bảng OCR không xác định được cột tên/địa chỉ không được giả lập thành record hợp lệ.

### Bước 5 — Tìm tên và xác minh địa chỉ

- Mỗi dòng Excel chỉ tìm trong PDF đã định tuyến cho dòng đó; không dò chéo tất cả PDF để “cứu” kết quả.
- Tên công ty được so sánh exact sau chuẩn hóa trước. Fuzzy chỉ tạo gợi ý `CẦN KIỂM TRA`, không tự xác nhận.
- Nếu tên có nhiều cơ sở trùng nhau, địa chỉ sau chuẩn hóa được dùng để phân biệt.
- `KHỚP` chỉ khi tên khớp và địa chỉ có đủ bằng chứng khớp sau chuẩn hóa địa giới.
- Tên khớp nhưng địa chỉ khác được ghi `KHÁC DỮ LIỆU`.
- Chỉ có tên tỉnh/thành mà không có thông tin đường/xã/phường/số nhà thì chưa đủ xác minh đúng cơ sở; kết quả để `CẦN KIỂM TRA`.

### Bước 6 — Xuất Excel

File tải xuống là bản sao của workbook gốc, giữ các Sheet và dữ liệu ban đầu. Trên Sheet được chọn, ứng dụng thêm/cập nhật các cột:

- `Kết quả đối chiếu`
- `Tên trong PDF`, `Địa chỉ trong PDF`
- `Địa chỉ Excel sau chuẩn hóa`, `Địa chỉ PDF sau chuẩn hóa`
- `Đối chiếu địa chỉ`
- `PDF nguồn`, `Trang PDF`
- `Phương pháp`, `Góc xoay OCR`, `Lật ảnh OCR`, `OCR confidence`
- `Ghi chú đối chiếu`, `Địa bàn định tuyến`, `PDF được kiểm tra`

Thêm Sheet `Tổng hợp đối chiếu` với thống kê trạng thái, nhóm địa bàn/PDF và tình trạng đọc từng PDF. File đầu vào không bị ghi đè.

## Nguồn dữ liệu địa giới cũ → mới

Ứng dụng dùng hai lớp dữ liệu:

1. **Ánh xạ tỉnh/thành:** được đóng gói trong `src/admin_address.py`, dựa trên việc sắp xếp 63 đơn vị cấp tỉnh thành 34 đơn vị cấp tỉnh hiện hành từ ngày 01/07/2025.
2. **Ánh xạ xã/phường:** khi khởi chạy lần đầu, ứng dụng tải CSV công khai `xa-cu-moi.csv` từ repository `HuyChuong/vietnam-administrative-units`, lưu tại `data/admin_crosswalk/xa-cu-moi.csv` và tái sử dụng local ở lần chạy sau. Dataset có 10.618 dòng, trường `pham_vi` ghi nhận các trường hợp một phần/phần còn lại; `ten_danh_muc_cu` bổ sung biến thể tên trong danh mục cũ; giấy phép CC BY 4.0. Chỉ tự chuyển xã/phường khi đích duy nhất có phạm vi `toàn bộ`; trường hợp một phần/phần còn lại cần review. Nguồn chính thức để đối chiếu khi có khác biệt: Cục Thống kê — Danh mục đơn vị hành chính và trang Đối chiếu mới/cũ.

**Bảo mật:** chỉ CSV tham chiếu địa giới công khai được tải về. XLSX/PDF của người dùng không được gửi lên GitHub hay dịch vụ ngoài; toàn bộ tài liệu khách hàng được xử lý trên máy local.

Nếu lần đầu chạy không có Internet hoặc không tải được CSV, phần mềm vẫn có thể định tuyến theo tỉnh/thành bằng bảng đóng gói, nhưng chuyển đổi xã/phường cũ → mới bị giới hạn. Ứng dụng sẽ hiện cảnh báo; sau khi tải thành công, cache hoạt động offline ở những lần chạy sau.

**Giới hạn không thể suy luận an toàn:** một xã/phường cũ có thể bị chia thành nhiều xã/phường mới. Nếu địa chỉ chỉ ghi tên xã/phường cũ mà không có thành phần đường/số nhà hoặc chỉ dẫn khu vực đủ để xác định một phần cụ thể, không có phép thay chuỗi nào cho ra một kết quả duy nhất. Phần mềm giữ `CẦN KIỂM TRA`, không tự chọn một đơn vị mới.

Attribution: Source: Địa Chỉ Việt (diachiviet.com), dataset `xa-cu-moi.csv`, mirrored at `HuyChuong/vietnam-administrative-units`, CC BY 4.0. Tham chiếu chính thức: `https://danhmuchanhchinh.nso.gov.vn/Doi_Chieu_Moi.aspx`.

## Cài đặt thủ công

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py --server.address 127.0.0.1 --server.port 8504
```

Nếu không có `py -3.11`, dùng `python` trỏ tới Python 3.11+.

### Tesseract Windows

Cài Tesseract OCR (bản phân phối UB Mannheim thường dùng trên Windows). Cần executable `tesseract.exe` và các file dữ liệu `vie.traineddata`, `eng.traineddata`, `osd.traineddata`.

```powershell
where.exe tesseract
tesseract --version
tesseract --list-langs
```

Nếu binary đã cài nhưng không nằm trong PATH, đặt `TESSERACT_CMD` trỏ tới **file executable**, không phải thư mục `tessdata`:

```powershell
$env:TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"
```

### PaddleOCR (tùy chọn)

Không cần PaddleOCR để đọc PDF có text hoặc chạy Tesseract. Xem `requirements-ocr-paddle.txt` và cài PaddlePaddle wheel phù hợp nền tảng trước khi bật engine này.

## Kiểm thử

```powershell
python -m pytest -q
python -m compileall -q app.py src tests
```

Test dùng workbook/PDF giả lập. Các bài test địa giới dùng crosswalk fixture có kiểm soát để kiểm tra 34 tỉnh/thành hiện hành, tên cũ và tên danh mục cũ, chuyển đổi toàn bộ, trường hợp phạm vi một phần/bị chia tách, định tuyến file PDF cũ/mới và xác minh địa chỉ.

## Giới hạn đã biết

- Dataset xã/phường là dữ liệu tham chiếu công khai của bên thứ ba, không phải endpoint chính thức của Cục Thống kê; tài liệu/quyết định chính thức có ưu tiên nếu có khác biệt.
- Một số địa chỉ cũ không đủ thành phần để xác định duy nhất xã/phường mới; những dòng này cần kiểm tra, không thể tự động kết luận an toàn.
- Định tuyến PDF tự động dựa trên địa danh trong địa chỉ và tên file. PDF đặt tên hoàn toàn chung chung (ví dụ `scan001.pdf`) không thể tự xác định tỉnh/thành chỉ từ tên file; cần đổi tên file theo địa bàn hoặc bổ sung khả năng nhận diện tiêu đề PDF ở giai đoạn sau.
- Native table extraction/OCR là heuristic; confidence cao không bảo đảm tên doanh nghiệp đúng.
- Streamlit tương tác trên Windows và toàn bộ 9 PDF chưa được kiểm tra end-to-end trong sandbox hiện tại.
- PaddleOCR cài đặt/inference chưa được xác minh.

## Ghi chú hiệu năng (v6)

Bản v5 có thể trông như bị treo ngay sau thông báo tải crosswalk: mỗi dòng Excel gọi `resolve_address()`, hàm cũ quét tuần tự hơn 10.000 tên xã/phường cũ và hàng nghìn tên mới. v6 tạo compact index khi nạp crosswalk và tìm bằng n-gram từ địa chỉ. Smoke benchmark với workbook mẫu 212 dòng và crosswalk tổng hợp 10.586 dòng: tạo index khoảng 0,46 giây, định tuyến 212 địa chỉ khoảng 0,56 giây trên môi trường phát triển; đây là benchmark tổng hợp, không phải đo trên máy Windows. UI cũng hiển thị spinner “Đang phân tích và định tuyến...” trong bước này.

## Tiếp quản

- Quy tắc nghiệp vụ: `docs/ADDRESS_ROUTING_RULES.md`
- Dữ liệu địa giới: `docs/ADMIN_ADDRESS_DATA.md`
- Tiến độ và test: `docs/PROGRESS.md`
- Kiến trúc: `docs/ARCHITECTURE.md`
- Khảo sát file ban đầu: `docs/PHASE_0_MAPPING.md`
- Đặc tả gốc: `docs/QUY_TRINH_TOOL_DOI_CHIEU_XLSX_PDF_OCR.md`

Entry point duy nhất dành cho người vận hành là `app.py` (hoặc `RUN_APP.bat`). `review_app.py` và benchmark OCR là công cụ phát triển cũ, không thuộc luồng vận hành này.

## Cài đặt Windows dành cho người dùng cuối (bản Setup)

Bản phát hành thương mại/nội bộ dùng **một file cài đặt** `XLSX-PDF-Reconciler-Closed-Beta-Setup-<version>.exe`. Bản Setup đóng gói Python runtime, Streamlit và thư viện, Tesseract OCR cùng ba model `vie`, `eng`, `osd`; người dùng cuối không phải cài Python, pip hoặc Tesseract riêng. Sau cài đặt mở ứng dụng từ Start Menu/Desktop.

- Build/installer source: `packaging/windows/README.md`.
- End-user steps: `packaging/windows/END_USER_INSTALL.txt`.
- Inno Setup giữ `AppId` cố định để bản Setup mới nâng cấp bản đã cài thay vì tạo ứng dụng thứ hai.
- Crosswalk cache, log và dữ liệu người dùng nằm tại `%LOCALAPPDATA%\\XLSX-PDF Reconciler`, không nằm trong thư mục cài đặt; do đó được giữ khi nâng cấp.
- Cơ chế hiện tại là **cập nhật bằng cách chạy Setup phiên bản mới**. Tự động kiểm tra/tải cập nhật bên trong app chưa bật vì chưa có URL phát hành/repository chính thức.

**Giới hạn phát hành hiện tại:** môi trường phát triển hiện tại là Linux. PyInstaller không tạo được Windows executable từ Linux. Vì vậy thư mục này có đầy đủ spec, script build Windows và GitHub Actions workflow, nhưng cần chạy workflow trên Windows runner để tạo file Setup.exe cuối cùng. Không được đổi tên ZIP source thành Setup.exe hoặc coi ZIP source là bộ cài.

## Phát hành và cập nhật ứng dụng Windows

Chi tiết quy trình build Setup.exe, tạo GitHub Release, cập nhật phiên bản và bảo toàn dữ liệu người dùng: `docs/WINDOWS_DISTRIBUTION.md`. Đây là cơ chế cập nhật bằng Setup phiên bản mới; in-app auto-update chưa được bật.


## Closed Beta 0.2.0 — Windows x64 distribution

- Release identity: `VERSION=0.2.0`, `RELEASE_CHANNEL=CLOSED_BETA`.
- Supported delivery platform: **Windows 10/11 x64 only**. No macOS/Linux installers are planned for this beta.
- 0.2.0 preserves the 0.1.0 modularization boundary and established XLSX → PDF routed reconciliation behavior; it focuses on Windows packaging, checksum delivery, and an explicit 0.1.0 → 0.2.0 upgrade test.
- The Windows workflow runs on `windows-latest` and responds to tag `v0.2.0` (or manual dispatch). It uploads Setup.exe and a SHA-256 sidecar, and creates a prerelease for version tags.
- The installer uses the same Inno Setup `AppId` as 0.1.0 so upgrades remain in-place and user data stays in `%LOCALAPPDATA%\XLSX-PDF Reconciler`.
- The source ZIP is not the end-user installer. This session is Linux and has no connected repository/Windows build runner, so the actual Windows Setup.exe has **not** been produced here. A real `windows-latest` run followed by clean Windows 10/11 QA is required.
- Known OCR gate: the build still pins Tesseract 5.5.3.20260724. Upstream 5.5.5 lists security fixes; keep this release to controlled beta testing until a patched Windows x64 build has been verified and OCR regression rerun.
- Handoff: `docs/XLSX-PDF-Reconciler-Closed-Beta-0.2.0-Handover.docx`.
