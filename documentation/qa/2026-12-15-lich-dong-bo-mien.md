# Lịch đồng bộ XSMT/XSMN về muộn gần một ngày — 15-12-2026

## Triệu chứng

Tối 15-12-2026 lúc 19:00 giờ VN, `data/regions/xsmt.csv` và `xsmn.csv` mới có tới kỳ 14-12, dù kỳ 15-12 của cả hai
miền đã quay xong lúc khoảng 17:40. Kiểm toán sản xuất (`production_audit`) không xét sổ miền, nên không báo gì.

## Nguyên nhân

`regional-results.yml` chỉ có một dòng cron `25 13 * * *` (20:25 giờ VN). Mỗi dòng cron của GitHub giữ tối đa một sự
kiện chờ, và hàng đợi những ngày này trễ 14–21 giờ (`documentation/operations/scheduling.md`). Đây là cùng một nguyên
nhân đã làm lỡ lịch XSMB và Vietlott.

| Mốc hẹn | Lượt chạy thật (giờ VN) | Trễ | Kết quả kỳ trước về sau |
| --- | --- | --- | --- |
| 09-12 20:25 | 10-12 11:18 | 14 giờ 53 | 17 giờ 41 |
| 10-12 20:25 | 11-12 13:40 | 17 giờ 15 | 20 giờ 02 |
| 11-12 20:25 | 12-12 13:37 | 17 giờ 12 | 19 giờ 58 |
| 12-12 20:25 | 13-12 12:16 | 15 giờ 51 | 18 giờ 39 |
| 13-12 20:25 | 14-12 11:27 | 15 giờ 02 | 17 giờ 48 |
| 14-12 20:25 | 15-12 17:53 | 21 giờ 28 | 24 giờ 15 |

Cột cuối tính từ 17:40 (kỳ quay xong) tới commit `data: sync XSMT/XSMN`. Lượt 15-12 17:53 chạy trước 18:00, nên ngày
đích của nó vẫn là 14-12 và nó không lấy kỳ 15-12.

## Sửa

- **24 dòng cron**, mỗi dòng một giờ cố định (`51 H * * *`, H = 0…23). Đây là cách đã dùng cho `live-results.yml` và
  `vlm-results.yml`. Dù GitHub trễ bao nhiêu, sau 18:00 giờ VN luôn có một lượt trong vòng một giờ.
- **Job `due`** chặn lượt hẹn giờ thừa. Job chỉ lấy `src/core` và `data/regions` bằng sparse checkout, có quyền
  `contents: read`, và chỉ dùng thư viện chuẩn.
  - Lượt hẹn giờ dừng khi cả XSMT lẫn XSMN đã có ngày đích.
  - Thiếu một miền, hoặc không đọc được tệp, thì chạy đủ.
  - Lượt push và chạy tay luôn chạy đủ.
  - Job `sync` chỉ chạy khi `needs.due.outputs.run == 'true'`.
- **Luật ngày đích một chỗ**: `core.regional_domain.required_date` (trước 18:00 giờ VN là hôm qua, sau đó là hôm nay).
  `regional_lottery.py --require-latest` và cổng `due` cùng gọi hàm này; trước đây luật được viết thẳng trong CLI.

## Kiểm thử

- `tests/repo/test_regional_results_schedule.py`:
  - Mỗi dòng cron khớp đúng một lần mỗi ngày, ít nhất 24 dòng, không đặt ở phút 0 hay 30.
  - Với độ trễ 0, 4, 8, 13, 15, 17, 21 và 23 giờ, lượt đầu sau 18:00 giờ VN đến trong vòng một giờ. Chính luật này cũng
    được ghim trên lịch cũ: chờ 2 giờ 25 phút khi không trễ, và hơn 15 giờ khi trễ 17 giờ.
  - Job `sync` cần `due` và đọc đúng tên đầu ra; job `due` chỉ có quyền đọc.
  - Bước cổng được chạy bằng bash với tệp dựng sẵn, trong các trường hợp:
    - cả hai miền có ngày đích;
    - thiếu một miền, hoặc thiếu tệp;
    - sự kiện push hoặc chạy tay;
    - dữ liệu đúng bằng ngày đích.
- `tests/core/test_regional_domain.py`:
  - Ngày đích ở 00:00, 17:59:59, 18:00 và 23:59.
  - Lệnh đồng bộ dùng đúng `required_date` khi có `--require-latest`.
- Đột biến, 9/9 đỏ:

| Đột biến | Phép kiểm đỏ |
| --- | --- |
| Mốc 17 giờ | `test_both_regions_are_due_for_today_only_after_their_draws_have_finished` |
| Chạy tay cũng bị cổng chặn | `test_a_scheduled_run_stops_only_when_both_regions_already_have_the_target_day[workflow_dispatch…]` |
| Một miền đủ là dừng | như trên `[schedule-latest1…]` |
| Đòi ngày sau ngày đích | `test_a_scheduled_run_stops_on_the_target_day_itself` |
| Bỏ cổng ở job `sync` | `test_the_sync_job_runs_only_when_the_gate_says_so` |
| Bớt một dòng cron | `test_every_line_fires_at_one_fixed_minute_every_day` |
| CLI giữ luật riêng | `test_the_sync_command_requires_the_same_day_the_workflow_gate_waits_for` |
| Lỗi đọc tệp coi như có dữ liệu | `test_a_scheduled_run_stops_only_when_both_regions_already_have_the_target_day[schedule-latest3…]` |
| Job `due` mang quyền ghi | `test_the_sync_job_runs_only_when_the_gate_says_so` |

Bản đồ workflow dựng lại bằng `scripts/ops/workflow_map.py --write`.
