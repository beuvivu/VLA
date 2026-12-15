# Ân hạn đăng kết quả cho workflow tự cập nhật Vietlott — 15-12-2026

## Triệu chứng

«VLM · Tự cập nhật kết quả từng sản phẩm Vietlott» (`vlm-results.yml`) đỏ gần như mọi tối có quay. Tối 15-12-2026 hai
lượt 18:28 và 18:40 đỏ vì Power 6/55 và Max 3D Pro «behind_schedule». Đỏ thường ngày làm lu mờ đỏ thật: ngày 11 → 13-12
sổ Mega 6/45 lệch mã kỳ (`qa/2026-12-14-so-mega-lech-ma-ky.md`) và workflow đỏ suốt hai ngày, lẫn trong đỏ thường ngày.

## Nguyên nhân

`vlm.updates.schedule.freshness` coi kỳ quay 18:00 là đến hạn lúc 18:30 (Lotto 5/35: 13:10 và 21:10). Chỉ cần nguồn
chưa đăng kỳ ấy là trạng thái thành `behind_schedule` ngay, và `vlm-update --once` thoát mã 1. vietlott.vn trả trang
thử thách Cloudflare cho runner, nên kết quả đến từ nguồn dự phòng, và nguồn dự phòng thường đăng sau 18:30.

Số đo trên log của 41 lượt chạy buổi tối (18:00–21:30), 28-11 → 15-12-2026. Mốc là giờ tạo lượt chạy; bước cập nhật
chạy 1–3 phút sau đó:

| Tối | Sản phẩm | Lượt cuối còn thiếu | Lượt đầu đã có |
| --- | --- | --- | --- |
| 02-12 | Max 3D | 18:45 | 20:52 |
| 03-12 | Max 3D Pro | 01:09 hôm sau | trước 18:27 ngày 04-12 |
| 03-12 | Lotto 5/35 kỳ 13:00 | 20:46 | 20:51 |
| 09-12 | Max 3D | 18:57 | 19:44 |
| 10-12 | Power 6/55, Max 3D Pro | 18:32 | 21:28 |
| 11-12 | Max 3D | 18:46 | 19:00 |
| 12-12 | Power 6/55 | 18:51 | 18:58 |
| 12-12 | Max 3D Pro | 18:58 | 19:18 |
| 15-12 | Power 6/55, Max 3D Pro | 18:40 | (lượt sau) |

Mega 6/45 các tối 02-12 và 09-12 đã có từ lượt 18:45 và 18:57.

## Sửa

- `schedule.PUBLICATION_GRACE` = 90 phút. Khi CHỈ thiếu đúng kỳ vừa đến hạn, `freshness` trả `publication_pending`
  (`verified = false`, `expected_through` là giờ chốt, ghi chú nêu mốc quá hạn) cho tới giờ chốt + 90 phút. Sau đó, hoặc
  khi thiếu cả kỳ trước (dữ liệu sau ân hạn vẫn chậm), trạng thái là `behind_schedule` như cũ. Phép xét là: lùi đồng hồ
  90 phút, dữ liệu đã đủ chưa? Thiếu dữ liệu hoàn toàn thì không có ân hạn.
- `UpdateRunner` thăm dò lại trong 5 phút khi `publication_pending`, như khi `behind_schedule`. Thiếu điểm này thì sau
  19:00 (hết cửa sổ trực tiếp) nhịp thăm dò thành 1 giờ và kết quả về chậm hơn.
- `vlm-update --once` không coi `publication_pending` là lỗi (`cli.unhealthy` không đổi).
- Bảng tóm tắt của workflow có thêm `publication_pending` (trước đó trạng thái lạ in «unavailable»).
- Keno và Bingo18 không có giờ chốt từng kỳ (`latest_completed_slot` trả `None`), nên không đổi. Ân hạn của bản sao
  (`MIRROR_GRACE`) vẫn như trước.

## Phát lại trên log thật

Chạy luật mới trên đúng ngày dữ liệu mà từng lượt buổi tối đã in ra (Lotto giữ trạng thái cũ vì log không in số kỳ trong
ngày): 21/41 lượt đỏ theo luật cũ, 11/41 theo luật mới. Mười lượt hết đỏ là 02-12 18:45, 04-12 18:27, 09-12 18:57,
10-12 18:32, 11-12 18:34 / 18:46 / 19:00 / 19:18 và 15-12 18:28 / 18:40. Mười một lượt vẫn đỏ đều là sự cố thật:

- Max 3D Pro và Lotto kỳ 13:00 ngày 03-12 (ba lượt 20:46–20:54);
- sổ Mega lệch mã kỳ: 11-12 từ 20:44, và cả sáu lượt tối 12-12.

Ngày 11-12, sự cố Mega được báo từ 20:44 thay vì 18:34.

## Kiểm thử

- `vietlott/tests/test_vlm_updates.py`:
  - 13 trường hợp ở biên ân hạn: 18:29, 18:30, 19:59, 20:00; Lotto 14:39/14:40 và 22:39/22:40; thiếu hai kỳ; chưa có
    dữ liệu.
  - Runner thăm dò lại trong 5 phút lúc 19:30.
  - CLI thoát 0 lúc 19:00 và thoát 1 lúc 20:00 với cùng dữ liệu.
  - Ba phép kiểm cũ đổi kỳ vọng, cùng lý do: lúc 22:00, Lotto mới có một kỳ trong ngày giờ là `publication_pending`
    (quá 22:40 mới `behind_schedule`). Lúc 13:10, Lotto thiếu kỳ 13:00 cũng `publication_pending`. Phép kiểm CLI «thoát 1
    khi dữ liệu chậm» chuyển đồng hồ sang 20:00.
- `tests/repo/test_vietlott_update_summary.py`: mọi trạng thái `schedule.py` và `runner.py` có thể trả đều hiện đúng tên
  trong bảng tóm tắt. Phép kiểm đọc chúng từ cây cú pháp của mã engine, không chép tay.
- Đột biến, 8/9 đỏ:

| Đột biến | Phép kiểm đỏ |
| --- | --- |
| Bỏ nhánh ân hạn | `test_date_only_fast_results_and_one_lotto_draw_cannot_certify_current_results` |
| Ân hạn 0 phút | như trên |
| Ân hạn 60 phút | `test_only_the_draw_just_due_gets_a_publication_grace[…19:59…]` |
| Ân hạn cả khi thiếu kỳ cũ | `test_date_only_fast_results_and_one_lotto_draw_cannot_certify_current_results` |
| Runner thôi thăm dò 5 phút khi chờ | `test_pending_weekly_result_is_still_retried_within_five_minutes_after_live_window` |
| CLI coi chờ là lỗi | `test_cli_once_waits_for_publication_before_failing[…19:00…]` |
| Bảng tóm tắt thiếu trạng thái mới | `test_summary_shows_every_freshness_status_the_engine_can_report` |
| Ghi chú nêu sai mốc quá hạn | `test_only_the_draw_just_due_gets_a_publication_grace[…18:30…]` |
| Bỏ điều kiện «đã có dữ liệu» | sống: đột biến tương đương (chưa có dữ liệu thì phép xét lùi 90 phút vẫn thiếu), nên điều kiện đã bỏ khỏi mã |

- Bộ kiểm engine đầy đủ: 1 106 phép kiểm, 0 lỗi, 4 bỏ qua; ruff sạch.
