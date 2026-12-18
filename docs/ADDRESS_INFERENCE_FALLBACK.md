# Fallback suy luận địa bàn khi thiếu tỉnh/thành ở cuối địa chỉ

**Phiên bản triển khai hiện tại:** 1.2.0  
**Phạm vi:** chỉ chạy khi trường địa chỉ Excel không chứa tỉnh/thành cũ hoặc mới được resolver nhận diện.

## 1. Thứ tự bằng chứng

1. Tỉnh/thành ghi rõ trong địa chỉ: ưu tiên tuyệt đối, không ghi đè bằng clue khu công nghiệp.
2. Xã/phường cũ hoặc mới được crosswalk ánh xạ duy nhất.
3. Quận/huyện cũ trong crosswalk: chỉ tự suy luận khi tên quận/huyện cho ra một tỉnh/thành duy nhất. Tên trùng ở nhiều tỉnh thì không đoán.
4. Khu công nghiệp/khu kinh tế đặc trưng trong chính địa chỉ: sử dụng `src/location_clues.py`. Các tên chung phải kèm ngữ cảnh như huyện/xã; nhiều clue xung đột thì không định tuyến.
5. Không đủ bằng chứng: `CHƯA XÁC ĐỊNH PDF` / `CẦN KIỂM TRA`.

Tên công ty không được sử dụng để suy luận tỉnh/thành. Clue này chỉ lấy từ trường địa chỉ/khu nhà máy.

## 2. Danh mục clue offline được tích hợp

| Clue trong địa chỉ | Địa bàn hiện hành | Địa danh PDF cũ ưu tiên | Ngữ cảnh bổ sung |
|---|---|---|---|
| KCN Bàu Bàng | Thành phố Hồ Chí Minh | Bình Dương | Không bắt buộc |
| KCN Sóng Thần 3 | Thành phố Hồ Chí Minh | Bình Dương | Không bắt buộc |
| KCN Quốc tế Protrade | Thành phố Hồ Chí Minh | Bình Dương | Không bắt buộc |
| KCN Thới Hòa | Thành phố Hồ Chí Minh | Bình Dương | Không bắt buộc |
| KCN Nam Tân Uyên | Thành phố Hồ Chí Minh | Bình Dương | Không bắt buộc |
| KCN Phú Mỹ II mở rộng | Thành phố Hồ Chí Minh | Bà Rịa - Vũng Tàu | Không bắt buộc |
| KCN Đông Xuyên | Thành phố Hồ Chí Minh | Bà Rịa - Vũng Tàu | Không bắt buộc |
| KCN Mỹ Xuân B1-Tiến Hùng | Thành phố Hồ Chí Minh | Bà Rịa - Vũng Tàu | Không bắt buộc |
| KCN chuyên sâu Phú Mỹ 3 | Thành phố Hồ Chí Minh | Bà Rịa - Vũng Tàu | Không bắt buộc |
| KCN Bàu Xéo | Thành phố Đồng Nai | Đồng Nai | Không bắt buộc |
| KCN Sông Mây | Thành phố Đồng Nai | Đồng Nai | Không bắt buộc |
| KCN Long Thành | Thành phố Đồng Nai | Đồng Nai | Cần có Long Thành / Tam An / Đồng Nai |
| KCN Trà Nóc I/II | Thành phố Cần Thơ | Cần Thơ | Không bắt buộc |
| KKT Dung Quất | Tỉnh Quảng Ngãi | Quảng Ngãi | Không bắt buộc |
| KCN Tam Hiệp | Thành phố Đà Nẵng | Quảng Nam | Cần có Núi Thành / Quảng Nam / Chu Lai |
| KCN Tân Đức | Tỉnh Tây Ninh | Long An | Cần có Đức Hòa / Hựu Thạnh |
| KCN Hải Sơn | Tỉnh Tây Ninh | Long An | Cần có Đức Hòa / Đức Hòa Hạ / Bến Lức |
| KCN Hòa Bình | Tỉnh Tây Ninh | Long An | Cần có Nhị Thành / Thủ Thừa / Long An |
| KCN Hiệp Phước | Thành phố Hồ Chí Minh | Thành phố Hồ Chí Minh | Cần có Nhà Bè / Hiệp Phước |
| KCN Đông Nam | Thành phố Hồ Chí Minh | Thành phố Hồ Chí Minh | Cần có Củ Chi / Hòa Phú |

Danh mục là các clue đặc trưng được xác nhận từ những địa chỉ có trong workbook mẫu và nguồn tham khảo khu công nghiệp. Đây không phải danh mục đầy đủ tất cả khu công nghiệp ở Việt Nam. Khi bổ sung clue mới, phải thêm nguồn kiểm chứng, kiểm thử alias không dấu/viết tắt và test trường hợp thiếu ngữ cảnh.

## 3. Đã kiểm tra bằng workbook mẫu

Trong 212 dòng Excel mẫu, khi dùng `AdminAddressResolver()` không có CSV crosswalk xã/phường (chỉ còn map tỉnh/thành tĩnh và clue khu công nghiệp), fallback clue đã tự nhận diện được **23 dòng** vốn không ghi tỉnh/thành. Các ví dụ gồm:

- Dòng 2: KCN Bàu Bàng → TP.HCM; ưu tiên `BinhDuong.pdf` nếu có.
- Dòng 3: KCN Phú Mỹ II mở rộng → TP.HCM; ưu tiên PDF Bà Rịa - Vũng Tàu nếu có.
- Dòng 118: KKT Dung Quất → Quảng Ngãi.
- Dòng 119: KCN Tam Hiệp + Núi Thành → Đà Nẵng.
- Dòng 122/199: địa danh Hội An → Đà Nẵng.
- Dòng 128/133: KCN Long Thành + Tam An/Long Thành → Đồng Nai.
- Dòng 130: KCN Bàu Xéo → Đồng Nai.
- Dòng 139/210: KCN Tân Đức/Hải Sơn + Đức Hòa → Tây Ninh.
- Dòng 142: KCN Trà Nóc II → Cần Thơ.
- Dòng 153: KCN Sông Mây → Đồng Nai.
- Dòng 162/163: KCN Hiệp Phước/Đông Nam + địa chỉ Nhà Bè/Củ Chi → TP.HCM.
- Dòng 197: KKT Dung Quất → Quảng Ngãi.

Đây là phép thử định tuyến trên dữ liệu khách hàng đã cung cấp, không phải kết quả đối chiếu doanh nghiệp trong PDF và không khẳng định các địa chỉ này đã được xác minh ở cấp số nhà.

## 4. Nguồn tham khảo

- KCN Bàu Bàng — Invest Vietnam: https://investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-bau-bang.html
- KCN Quốc tế Protrade — Invest Vietnam: https://investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-quoc-te-protrade-pitp.html
- KCN Nam Tân Uyên — Invest Vietnam: https://investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-nam-tan-uyen.html
- KCN Phú Mỹ II mở rộng — NSO/IDICO: https://nso.com.vn/vi/n/detail/kcn-phu-my-2-mo-rong-185
- KCN Đông Xuyên — Invest Vietnam: https://www.investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-dong-xuyen.html
- KCN Bàu Xéo — Invest Vietnam: https://www.investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-bau-xeo.html
- KCN Sông Mây — Invest Vietnam: https://www.investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-song-may.html
- KCN Trà Nóc II — Invest Vietnam: https://investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-tra-noc-2.html
- KCN Trà Nóc I/II — đơn vị hạ tầng CIPCO: https://cipco.vn/ve-chung-toi/gioi-thieu-cipco/
- KKT Dung Quất — Invest Vietnam: https://www.investvietnam.gov.vn/vi/kcn.pd/thong-tin-chung-ve-khu-kinh-te-dung-quat.html
- KCN Tam Hiệp — Invest Vietnam: https://investvietnam.gov.vn/vi/kcn.pd/kcn-tam-hiep.html
- KCN Tân Đức — Invest Vietnam: https://investvietnam.gov.vn/vi/kcn.pd/khu-cong-nghiep-tan-duc.html

## 5. Giới hạn cần giữ

- Fallback chỉ chạy nếu không tìm thấy tỉnh/thành trong địa chỉ. Nếu địa chỉ có tỉnh/thành, suffix đó có ưu tiên.
- Một địa chỉ có thể chứa tên khu công nghiệp dùng chung ở nhiều tỉnh. Những alias chung phải có context bắt buộc.
- Nếu hai clue chỉ tới hai tỉnh khác nhau, kết quả là `AMBIGUOUS_REGION`; không chọn PDF.
- Nếu một clue suy ra tỉnh nhưng tên PDF có nhiều biến thể legacy cùng thuộc vùng mới, PDF ưu tiên được chọn bằng `old_province` khi xác định được; nếu không đủ thông tin cho một file duy nhất thì không được tự xem là đã xác minh đúng nguồn.
- Khi clue chưa có trong danh mục và xã/phường/quận/huyện cũng không đủ duy nhất, dòng vẫn là `CHƯA XÁC ĐỊNH PDF`. Không sử dụng tên công ty để đoán nơi đặt nhà máy.
