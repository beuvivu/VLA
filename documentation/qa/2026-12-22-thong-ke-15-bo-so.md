# Thống kê theo 15 bộ số và màu nhiệt ở hàng chẵn — 22-12-2026

Thiết kế: [`architecture/2026-12-21-tao-dan-xu-huong-phuong-phap-dan.md`](../architecture/2026-12-21-tao-dan-xu-huong-phuong-phap-dan.md),
mục 4.

## Vì sao có bảng này

Bản thiết kế ngày 21-12 bỏ qua thẻ thống kê của trang tham chiếu vì cho rằng nhóm «Thống kê» của VLA đã có đủ. Đối chiếu
lại từng bảng ngày 22-12 thì thiếu một: tổng lượt và số kỳ chưa về theo 15 bộ số. Bảng ấy nay có trên
`cau-giai-dac-biet.html` (Đặc Biệt) và `cap-lon-loto.html` (LOTO), và `thong-ke.html` dẫn tới cả hai.

## Số đo

Hai bảng trên trang thật được đọc lại bằng Chromium rồi so với phép đếm riêng từ `data/xsmb.csv`, trên năm dải: 90 kỳ mặc
định, 22 kỳ tháng 12-2026, 389 kỳ 2024 → 27-01-2025, toàn bộ 4 304 kỳ, và 15 kỳ quanh Tết 2019. Cả 150 hàng trùng khít.

Tới kỳ 22-12-2026, bộ 00 (00 05 50 55) chưa về ở Đặc Biệt 147 kỳ, dài nhất trong 15 bộ. Kỳ quay công bằng không nhớ các kỳ
trước, nên con số ấy không làm xác suất kỳ sau của bộ khác đi.

## Lỗi màu nhiệt tìm thấy khi soi bảng

Ở ba trang Đặc Biệt (`cau-giai-dac-biet.html`, `chu-ky-dac-biet.html`, `giai-dac-biet-theo-tong.html`), ô tô nhiệt ở hàng
chẵn mất màu nền và chỉ còn màu chữ. Trên bảng 10 × 10 của trang Tần suất, một nửa số ô không hiện mức của mình. Lỗi có từ
trước, không do bảng mới.

Nguyên nhân: quy tắc sọc hàng chẵn của `stat_pages.css` có sáu lớp trong bộ chọn, còn quy tắc nhiệt của
`special_stat_pages.css` nhiều nhất năm, nên quy tắc sọc thắng. Các trang LOTO không bị vì bộ chọn nhiệt của chúng đã kèm
`table.sp-table.sp-grid-lines.sp-crosshair`. Quy tắc nhiệt của trang Đặc Biệt nay viết theo cùng cách. Khi thêm quy tắc
màu cho ô của `.sp-table`, viết đủ ba lớp ấy của bảng.

## Phép kiểm

| Tệp | Canh |
| --- | --- |
| `tests/frontend/number-families.test.mjs` (8 phép) | 15 bộ phủ đúng 100 số; mọi ô khớp phép đếm từng số trên lịch sử ngẫu nhiên 130 kỳ ở sáu dải; sổ ngắn hơn cửa sổ; dải rỗng; dấu đánh theo bộ khi đổi dải; mức nhiệt, nhãn đọc và chú giải |
| `tests/web/test_stat_heat_browser.py` (10 phép) | trên Chromium, mỗi mức nhiệt có đúng một màu ở mọi hàng và trong chú giải, các mức khác màu nhau; năm trang × sáng/tối |
| `tests/pages/test_special_stat_readability.py`, `test_loto_stat_readability.py`, `test_stats_overview.py` | thứ tự ba bảng, câu cỡ bộ, hai chú giải, liên kết của trang tổng quan tới đúng bảng |

Đột biến: 9/9 ở `stat_pages.js`, 5/5 ở hai trình dựng, và bỏ phần sửa màu nhiệt thì 6/10 phép kiểm Chromium đỏ (đúng ba
trang × hai nền; hai trang LOTO vẫn xanh).

Chromium ở 1 280 px (sáng, tối), 390 px (sáng) và 320 px (tối): trang không tràn ngang, không ô nào bị cắt chữ, không lỗi
console. Trên điện thoại, bảng cuộn ngang trong khung của nó.
