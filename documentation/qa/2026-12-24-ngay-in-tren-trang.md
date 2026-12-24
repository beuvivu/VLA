# Bộ bóc kết quả đọc ngày in trên trang — 24-12-2026

## Vấn đề

Bộ bóc gán NGÀY ĐƯỢC HỎI cho bảng giải nó tìm thấy, dù trang đang hiện kỳ nào. Hai hậu quả:

- **Ngày nghỉ.** Hỏi một ngày Tết, nguồn trả kỳ gần nhất đã quay, và kho nhận kỳ ấy dưới ngày nghỉ. Năm kỳ cuối trước Tết
  2015–2019 đã nằm sai ngày vì thế (`documentation/qa/2026-12-20-ngay-tet-2015-2019.md`). Chốt có sẵn chỉ là phép so «trùng
  khít kỳ đã lưu»: nó cần kỳ trước đã có trong sổ, nên hỏng khi bổ sung lịch sử đi lùi.
- **Trang có hai bảng.** Buổi sáng, trang live của nguồn chính đặt bảng TRỐNG của hôm nay ở trên, bảng ĐỦ của hôm qua ở dưới
  (đo lúc 09:00 ngày 24-12). Bộ bóc chọn bảng nhiều số nhất nên lấy bảng của hôm qua. Chỉ chốt «trùng khít» ngăn nó thành kết
  quả hôm nay.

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

`diagnose-live-sources.yml` chạy sáu lượt tối 24-12-2026 trên nhánh này, trước khi gộp, và hỏi đúng ngày 24-12. Mỗi ô là số giá
trị bóc được trên 27, trang live / trang theo ngày:

| Giờ Việt Nam | Lượt | `xoso.com.vn` | `mketqua.net` | `minhngoc.net.vn` |
|---|---|---|---|---|
| 18:12 | 51572822303 | 0 / 0 | 0 / 0 | 0 / kỳ 23-12 |
| 18:16 | 51573477465 | 1 / 2 | 2 / 2 | 2 / kỳ 23-12 |
| 18:20 | 51574118520 | 9 / 9 | 12 / 12 | 12 / kỳ 23-12 |
| 18:24 | 51574769882 | 19 / 19 | 21 / 21 | 21 / kỳ 23-12 |
| 18:28 | 51575397212 | 26 / 26 | 26 / 26 | 26 / kỳ 23-12 |
| 18:32 | 51576124046 | 26 / 27 | 27 / 27 | 27 / kỳ 23-12 |

- **Không đổi gì trong giờ quay.** Ở 30/36 trang, luật cũ và luật mới ra cùng kết quả từng ô. Từ 18:12, trang live của nguồn
  chính chỉ còn bảng của hôm nay; bảng hôm qua thấy buổi sáng đã bỏ.
- **Sáu trang còn lại là lỗi mà bản này chặn.** Trang theo ngày của `minhngoc.net.vn` trả trọn 27 số của kỳ 23-12 cho ngày 24-12
  suốt giờ quay, kể cả khi Đặc Biệt đã về. Luật cũ nhận đủ 27 ô ấy, chỉ còn chốt «trùng khít» chặn lại. Luật mới từ chối và nêu
  ngày của trang.
- Số của các trang trong cùng một lượt trùng nhau ở cả 837 lần so ô.

## Phép kiểm

- `tests/ingest/test_printed_dates.py`: sáu mẫu trang thật và mười mẫu dựng thêm vào `prize_pages.json`; bổ sung lịch sử đi lùi
  qua ngày nghỉ; chuyển nguồn; bản chụp live và bộ thăm dò không có sổ để so.
- `tests/worker/test_worker_parser_parity.py`, `test_worker_handler.py`: bản JavaScript trùng bản Python trên cùng các mẫu, có và
  không có ngày được hỏi.
- 35 đột biến ở hai bản đều bị bắt.

## Triển khai

Phần Python có hiệu lực ngay khi gộp. Bản Worker chưa ảnh hưởng gì: `docs/live.html` để trống `LIVE_WORKER_URL`, và
`worker/wrangler.toml` còn mã KV giữ chỗ, nên trang Live hiện không đọc Worker nào. Khi chủ dự án dựng Worker theo
`documentation/operations/live-worker.md` thì nó chạy luật mới ngay từ đầu.

## Giới hạn đã biết

`fetch_partial` và `fetchOne` của Worker chọn giữa các địa chỉ của một nguồn chỉ theo số giá trị bóc được. Nếu một địa chỉ hiện
kỳ cũ còn địa chỉ kia có bảng của hôm nay nhưng còn trống, nguồn ấy báo `StalePage` thay vì «chưa có số».

- Hiện không xảy ra được: cả ba nguồn chỉ có một địa chỉ cho mỗi loại trang.
- Nếu xảy ra thì chỉ nhãn lỗi khác đi. Cả hai trường hợp đều không có giá trị nào, nên nguồn dự phòng vẫn được hỏi.
- Thêm địa chỉ thứ hai cho một nguồn thì cho hàm bóc báo thêm «có bảng của ngày được hỏi hay không», ở cả hai bản. Đừng xoá tín
  hiệu `StalePage` mỗi khi địa chỉ sau đọc được trang: trang «không mở thưởng» cũng cho kết quả rỗng, và khi ấy trang cũ là bằng
  chứng duy nhất rằng ngày đó không quay.
