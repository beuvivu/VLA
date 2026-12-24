# Báo động khi sổ kết quả quá hạn hoặc workflow hỏng kéo dài (24-12-2026)

## 1. Vì sao cần

Ba sự cố gần đây kéo dài vì không có gì đỏ ở chỗ người ta nhìn:

- Sổ XSMT/XSMN đứng yên từ 28-11 đến 09-12 (`2026-12-09-dong-bo-mien-hong.md`).
- Sổ Mega 6/45 thiếu kỳ 11-12 tới 14-12 (`2026-12-14-so-mega-lech-ma-ky.md`).
- Keno và Bingo18 kẹt ở 16-12 suốt ngày 17-12 (`2026-12-17-khoang-ho-keno-bingo18.md`).

`watchdog.yml` chỉ canh XSMB. Các workflow kia có đỏ, nhưng mỗi lượt đỏ lẻ không nói được là đã hỏng bao lâu.

## 2. Cách báo

`overdue-alarm.yml` chạy hai lượt mỗi ngày (mốc cron 07:23 và 19:23 giờ VN), chỉ có quyền đọc, và gọi
`scripts/ops/check_overdue.py`. Lượt chạy đỏ khi có ít nhất một dòng dưới đây; bảng đủ mọi dòng nằm trong phần tóm tắt
của lượt.

| Kiểm | Đỏ khi | Hạn lấy từ |
|---|---|---|
| Sổ XSMB | thiếu kỳ đã quay quá 12 giờ | `core.time_policy.latest_complete_draw_date` (bỏ ngày nghỉ) |
| Sổ Miền Trung, Miền Nam | thiếu ngày đã quay quá 12 giờ | `core.regional_domain.required_date` |
| Bảy sản phẩm Vietlott | thiếu kỳ đã quay quá 12 giờ, Lotto 5/35 đếm đủ hai kỳ mỗi ngày | `vlm.updates.schedule.overdue` (bỏ hai ngày Tết) |
| Cả mười sổ trên | ngày cuối ở sau hôm nay, tức sổ ghi sai ngày (một ngày sai như thế làm sổ thiếu kỳ trông như đủ) | giờ Việt Nam |
| Mọi workflow có `cron` | từ ba lượt đỏ liền trên `main` và ít nhất 12 giờ chưa có lượt xanh | API lượt chạy của GitHub |

- Lượt bị huỷ hoặc đang chạy không tính, cũng không ngắt chuỗi đỏ.
- Mười hai giờ dài hơn mọi độ trễ bình thường của nguồn và của lịch GitHub hiện nay, nên một lần đỏ là có việc phải xem.
- GitHub không trả lời thì phần sổ vẫn được chấm và lượt chạy ghi một cảnh báo. GitHub từ chối (4xx) thì lượt chạy đỏ, vì
  khi ấy báo động không còn nhìn thấy gì.
- Báo động đứng riêng, không nằm trong `watchdog.yml`: lượt đỏ ở đó sẽ lẫn với việc tự phục hồi XSMB.

## 3. Phát lại trên lịch sử thật

Sổ trong git được chấm lại hai lần mỗi ngày (07:30 và 19:30), 81 thời điểm từ 14-11 đến 23-12:

| Sự cố | Lần báo đầu tiên |
|---|---|
| Keno, Bingo18 đứng ở 19-11 | 20-11 19:30 |
| Hai miền về muộn hơn nửa ngày (kỳ 23-11) | 24-11 07:30 |
| Hai miền đứng yên 28-11 → 09-12 | 29-11 07:30, sớm hơn mười ngày so với lúc phát hiện |
| Max 3D Pro thiếu kỳ 03-12 | 04-12 07:30 |
| Hai miền về muộn 17,5–24 giờ mỗi ngày | mỗi sáng 10 → 15-12, hết từ khi sửa lịch 15-12 |
| Mega thiếu kỳ 11-12 | 12-12 07:30 |
| Keno, Bingo18 kẹt ở 16-12 | 17-12 19:30 |

Mọi lần báo đều là sự cố thật. Từ 18-12 không còn lần nào.

Phần workflow được chấm mỗi ngày một lần trên 43 ngày lượt chạy thật của 12 workflow: `regional-results.yml` đỏ từ 30-11
tới 09-12, `vlm-results.yml` đỏ ngày 04-12, 12-12 và 13-12. Không workflow nào khác bị báo.

Lần phát lại đầu tiên chạy trên bản clone nông: các ngày trước 15-12 không có commit, `git show` rơi về sổ hiện tại, và kết
quả sạch một cách sai. Số ở trên lấy từ bản clone đủ sáu tuần.

## 4. Khi báo động đỏ

1. Đọc bảng tóm tắt: dòng nào đỏ, kỳ cuối là kỳ nào, workflow đỏ mấy lượt.
2. Sổ đỏ mà workflow của nó xanh: nguồn đổi hoặc lịch không nổ. Workflow đỏ: mở lượt đỏ đầu tiên của chuỗi.
3. Sửa nguyên nhân rồi bấm chạy lại `overdue-alarm.yml` để xác nhận. Đừng nới ngưỡng cho hết đỏ.

## 5. Phép kiểm

`tests/repo/test_overdue_alarm.py`: 32 phép, gồm biên hạn của từng sổ tới từng phút, sổ mất tệp, sổ ghi sai ngày, kỳ nghỉ Tết
2027, chuỗi đỏ, GitHub im lặng và GitHub từ chối, quyền của workflow, và đúng bộ thư viện mà workflow cài. 47 đột biến đều đỏ.

Lỗi tìm được khi viết và khi rà soát PR:

- `TimeoutError` có thông điệp rỗng nên mất mạng mà không có cảnh báo; dòng nạp bù ngày cũ chưa có phép kiểm.
- Mất tệp kết quả Vietlott thì lượt chạy dừng giữa chừng thay vì nêu tên bảy sản phẩm.
- Phép kiểm bộ thư viện đếm cả thứ Python nạp sẵn lúc khởi động, nên xanh ở máy viết mà đỏ trên runner có `setuptools`. Nay nó
  chỉ đếm thứ kịch bản nạp thêm.

## 6. Giới hạn

- Báo động chạy bằng lịch của GitHub nên có thể tới muộn nhiều giờ. Bộ lập lịch ngoài gọi được nó qua `workflow_dispatch`.
- Workflow chạy mỗi tuần một lần chỉ đủ ba lượt đỏ sau ba tuần.
- Workflow thôi chạy hẳn thì không có lượt đỏ; phần sổ bắt được các trường hợp làm kết quả đứng yên, các việc khác thì không.
