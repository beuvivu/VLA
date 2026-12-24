# Bộ bóc kết quả đọc ngày in trên trang — 24-12-2026

## Vấn đề

Bộ bóc gán NGÀY ĐƯỢC HỎI cho bảng giải nó tìm thấy, dù trang đang hiện kỳ nào. Hai hậu quả:

- **Ngày nghỉ.** Hỏi một ngày Tết, nguồn trả kỳ gần nhất đã quay, và kho nhận kỳ ấy dưới ngày nghỉ. Năm kỳ cuối trước Tết
  2015–2019 đã nằm sai ngày vì thế (`documentation/qa/2026-12-20-ngay-tet-2015-2019.md`). Chốt có sẵn chỉ là phép so «trùng
  khít kỳ đã lưu»: nó cần kỳ trước đã có trong sổ, nên hỏng khi bổ sung lịch sử đi lùi.
- **Đầu giờ quay.** Trang live của nguồn chính đặt bảng TRỐNG của hôm nay ở trên, bảng ĐỦ của hôm qua ở dưới. Bộ bóc chọn
  bảng nhiều số nhất nên lấy bảng của hôm qua, rồi chốt «trùng khít» bỏ cả nguồn. Các số đầu tiên của hôm nay chỉ hiện khi
  nguồn khác được hỏi.

## Đo trên runner trước khi sửa

`diagnose-live-sources.yml` chạy ba lượt sáng 24-12-2026. Mỗi lượt đọc cả trang live lẫn trang theo ngày của ba nguồn, in mọi
dòng mang ngày kèm vị trí so với bảng giải:

| Lượt | Ngày hỏi | Mục đích |
|---|---|---|
| 51486025187, 51487409186 | 17-02-2026 (mùng 1 Tết) | Ngày nghỉ; lượt sau in thêm phần nằm trên bảng giải |
| 51486931351 | 22-12-2026 (đã quay) | Đối chứng: trang có đủ kỳ được hỏi |

- Ngày của một bảng là dòng mang ngày đủ năm GẦN NHẤT phía trên nhãn giải Đặc Biệt đầu tiên của bảng ấy: cách 8–10 dòng ở
  `xoso.com.vn`, 3 dòng ở `mketqua.net`, 3–7 dòng ở `minhngoc.net.vn`.
- Tiêu đề trang và `<h1>` thường chép lại ngày được hỏi. Chúng không chứng minh gì.
- Ngày nghỉ: `xoso.com.vn` ghi «không mở thưởng», `mketqua.net` ghi «Không có kết quả», còn `minhngoc.net.vn` trả bảng của
  15-02-2026 dưới tiêu đề «17/02/2026». Nơi thứ ba là đúng lỗi đã gây ra năm kỳ sai ngày.

## Sửa

`ingest.sources.extract_partial_prize_map(text, selected_date)`:

1. Mỗi bảng mang ngày của dòng gần nhất phía trên nó, trong `BOARD_DATE_LINES` = 20 dòng và không vượt qua bảng trước. Dòng
   nêu hai ngày khác nhau, hay một ngày không có thật, không định ngày cho bảng nào.
2. Có bảng của đúng ngày được hỏi thì dùng bảng ấy, kể cả khi nó còn trống và bảng khác đầy đủ hơn.
3. Không có bảng của ngày được hỏi mà có bảng mang ngày khác và có số: trang đang hiện kỳ khác, ném `StalePage` kèm ngày ấy.
4. Không bảng nào có ngày: đọc như trước (bảng nhiều số nhất), và chốt «trùng khít kỳ đã lưu» vẫn canh.

`Lottery.fetch` gặp `StalePage` thì hỏi nguồn kế tiếp; mọi nguồn đều hiện kỳ khác thì ghi «ngày không quay, hoặc nguồn chưa đăng
kỳ mới» và bỏ ngày ấy, ở mọi mức đồng thuận. Vì thế bổ sung lịch sử lùi qua ngày nghỉ không còn đặt kỳ cũ vào ngày nghỉ.
`live_sync` và `fetch_results` ghi cùng lỗi `StalePage` mà không cần sổ. Worker có cùng luật ở `worker/src/prize_map.js`
(`tests/worker/test_worker_parser_parity.py` buộc hai bản ra cùng kết quả trên mọi mẫu).

## Đo giữa giờ quay

Chưa đo. Dự kiến tối 24-12-2026, sáu lượt từ 18:12 tới 18:32 giờ Việt Nam, trước khi gộp.

## Phép kiểm

- `tests/ingest/test_printed_dates.py`: sáu mẫu trang thật và mười mẫu dựng thêm vào `prize_pages.json`; bổ sung lịch sử đi lùi
  qua ngày nghỉ; chuyển nguồn; bản chụp live và bộ thăm dò không có sổ để so.
- `tests/worker/test_worker_parser_parity.py`, `test_worker_handler.py`: bản JavaScript trùng bản Python trên cùng các mẫu, có và
  không có ngày được hỏi.
- 35 đột biến ở hai bản đều bị bắt.

## Triển khai

Phần Python có hiệu lực ngay khi gộp. Worker do chủ dự án triển khai từ máy của mình như mọi lần
(`documentation/operations/live-worker.md`); chưa triển khai thì Worker vẫn chạy luật cũ, an toàn nhờ chốt «trùng khít kỳ đã lưu».
