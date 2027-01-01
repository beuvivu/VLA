# Ngày đầu năm: bảng 31-12 sẽ được đọc thành kỳ 01-01 — 31-12-2026

## Lỗi

`ingest.regional_lottery` nhận bảng kết quả miền Trung/Nam khi ngày được hỏi nằm Ở ĐÂU ĐÓ trong đầu bảng. Chuỗi `1/1` nằm trong
`31/12`, nên khi hỏi ngày 01-01-2027 mà trang còn hiện bảng 31-12, bộ đọc coi đó là kỳ 01-01 và ghi vào sổ. Sổ miền không sửa ngày
đã có đủ ô, nên bộ số sai nằm lại vĩnh viễn, còn kỳ 01-01 thật không bao giờ được lấy.

Đo mọi ngày của năm 2027 với các bảng cũ 1–9 ngày, luật cũ nhầm đúng một cặp: 01-01 với `31/12`. Cả năm có 1 304 cặp ngày nhầm
được, nhưng các cặp còn lại đòi trang hiện một bảng cũ hơn nhiều. Sổ hiện tại sạch: 450 ngày mỗi miền, không kỳ nào lặp lại, không
ngày nào hở.

## Sửa

- `shows_day` đọc ngày như một ngày trọn vẹn: không có chữ số nào dính liền hai đầu, năm in ra (nếu có) phải đúng. Thử 98 550 cách
  viết (sáu dạng ngày, mười lăm khung chữ, ba năm): mọi cách viết đúng ngày mà luật cũ nhận thì luật mới vẫn nhận.
- `sync_region` không ghi một bảng trùng khít kỳ TRƯỚC của sổ, dù đầu bảng in ngày nào. Nó in «trang ngày … còn hiện kỳ …, chưa
  ghi» và để lượt sau hỏi lại. Đây là chốt đã có ở XSMB (`Lottery.fetch`) và nay có ở miền. Chỉ so với kỳ trước ngày được hỏi:
  một dòng sai ở ngày sau không chặn được ngày quay thật.

Phép kiểm: `tests/ingest/test_regional_lottery.py`, `tests/ingest/test_regional_sync_freshness.py`. Mười hai đột biến đều đỏ.

## Diễn tập hai tối giao thừa

Chạy đúng các lệnh của job `update` và `reconcile` trong một bản clone bỏ đi. Đồng hồ máy đặt 18:40 giờ VN, mỗi tối thêm một kỳ giả
do `fair_endings` sinh ra.

| Bước | Tối 31-12-2026 | Tối 01-01-2027 |
|---|---|---|
| `pipeline.py --strict` | mã 0, 488 s | mã 0, 487 s |
| `monitor_health`, `production_audit --strict`, `reconcile_live_canonical`, `skill_monitor` | mã 0 cả bốn | mã 0 cả bốn |
| Tệp còn bẩn sau khi commit | 0 | 0 |

Sau tối thứ hai:

- 584 phép kiểm của `verify-published-pages` xanh trên các trang vừa dựng.
- 48 trang mở trong Chromium với đồng hồ trình duyệt đặt 19:30 ngày 01-01-2027: không lỗi JavaScript, không «NaN», «undefined» hay
  ngày sai khuôn.

Các phần còn lại của hệ thống cũng được chạy qua giao thừa:

- **Miền Trung/Nam.** Sáu bước của job `sync` chạy với kỳ giả của đúng các đài thứ Năm 31-12 và thứ Sáu 01-01: mã 0 cả mười hai
  lượt.
- **Trang Live** ở 08:00, 18:16 và 19:30 ngày 01-01-2027, mở bằng địa chỉ thật với dữ liệu của bản clone: «hôm qua 31/12», «hôm nay
  01/01», «ngày mai 02/01» đúng chỗ, không lỗi JavaScript, không tệp nào vắng.
- **Các kịch bản quyết định.** `finalization_due.py` ở 19 thời điểm trong năm trạng thái (đã chốt 31-12, đang quay, vừa có kỳ, đã
  chốt 01-01, đã đối soát), `pages_deploy_window.py` ở bốn, `check_overdue.py` ở bốn: chỉ chạy khi thật sự thiếu kỳ, dự báo hay đối
  soát, và chỉ báo sổ thật sự thiếu.
- **Bộ phép kiểm** với đồng hồ đặt 10:00 ngày 01-01-2027 và 12:00 ngày 06-02-2027 (đang nghỉ Tết): 5 341 phép kiểm của trang và cả
  bộ của engine Vietlott xanh ở hai mốc, nên CI không đỏ chỉ vì ngày đổi.

## Ngày 01-01-2027 thật

| Sổ | Kỳ 01-01-2027 |
|---|---|
| XSMB | đủ 27 giải lúc 18:32, không ô nào trùng kỳ 31-12; phân tích và dự báo kỳ 02-01 vào `main` lúc 18:41 |
| Miền Trung | Gia Lai, Ninh Thuận: đúng đài thứ Sáu, mỗi đài 18 giải, không trùng bảng cũ nào |
| Miền Nam | Bình Dương, Trà Vinh, Vĩnh Long: đúng đài thứ Sáu, mỗi đài 18 giải, không trùng bảng cũ nào |
| Vietlott | Mega 6/45 #1609, Max 3D #1179, Lotto 5/35 #1103 (kỳ 13:00), Keno tới #308685 và Bingo18 tới #203816, đều vào sổ trước 19:43 |

Cả 47 trang mở trên địa chỉ thật bằng Chromium: không lỗi JavaScript, không ngày sai khuôn. Bảng Đặc Biệt theo tuần giữ 31-12 và
01-01 trên cùng một hàng, bảng theo năm có hàng 2027.

## Những chỗ khác đã soát cho ngày đổi năm

| Chỗ | Kết quả |
|---|---|
| Bộ đọc ngày in của XSMB | đòi năm in trên trang, nên không nhầm được |
| Bộ đọc của Vietlott | lấy ngày kèm năm từ liên kết của kỳ |
| Tệp tháng của Keno, Bingo18 | sang `2027-01` được; thiếu tệp tháng mới thì coi là chưa có kỳ, không hỏng |
| Đặc trưng «từ đầu năm», «từ đầu tháng» của Cầu Kèo | năm chưa có kỳ nào vẫn tính được |
| Gom theo tuần | trang dùng ngày thứ Hai đầu tuần, Python dùng năm ISO kèm tuần ISO, nên 31-12-2026 và 01-01-2027 ở cùng một tuần |
| Ngày trong trình duyệt và Worker | tính bằng UTC, không cộng tay ngày/tháng |
| Lịch nghỉ Tết 2027 | đã khai cho XSMB và Vietlott |
