# Tinh gọn workflow: hết đỏ giả, bớt lượt chạy không làm gì

Chủ dự án yêu cầu ngày 31-12-2026: bỏ các workflow không cần, chỉnh các workflow tự động cho gọn nhẹ và không lỗi.

## Đo trước khi sửa

28 tệp trong `.github/workflows/`. Năm ngày 26 → 30-12-2026 có 1 138 lượt chạy:

| Workflow | Lượt mỗi ngày | Xanh / đỏ / huỷ | Phút mỗi ngày |
|---|---:|---:|---:|
| `vlm-results.yml` | 57 | 0 / 266 / 19 | 362 |
| `live-results.yml` | 24 | 112 / 0 / 7 | 277 |
| `daily_update.yml` | 8 | 27 / 0 / 13 | 265 |
| `vietlott-results.yml` | 64 | 301 / 0 / 2 | 138 |
| `ci.yml` | 3,8 | 17 / 1 / 1 | 49 |
| `update-data.yml` | 13,4 | 51 / 0 / 16 | 34 |
| `daily_prediction.yml` | 12,4 | 54 / 0 / 8 | 21 |
| `vlm-update.yml` | 2 | 9 / 0 / 1 | 16 |
| `regional-results.yml` | 24 | 118 / 0 / 0 | 10 |
| `vlm-ci.yml` | 1,4 | 4 / 3 / 0 | 9,5 |
| `watchdog.yml` | 10 | 50 / 0 / 0 | 8 |
| `overdue-alarm.yml` | 2 | 0 / 10 / 0 | 1,5 |

Bốn lượt đỏ của `ci.yml` và `vlm-ci.yml` là lỗi của chính các PR Dependabot đang chạy, không phải của `main`.

## Phần 1: `vlm-results.yml` đỏ 266/266 lượt

**Nguyên nhân gốc: Bingo18.** Bản sao cộng đồng mất thứ tự quay từ 24-12, cổng kiểm từ chối nó đúng như thiết kế, và không
nguồn nào khác được phép thay. Cách sửa ở `2026-12-26-bingo18-mat-thu-tu-quay.md` (phần bổ sung 31-12): ghép ba mặt của bản sao
với thứ tự quay của kho thứ hai.

**Đỏ không phân biệt được loại lỗi.** `vlm-update --once` trả mã 1 cho cả «một nguồn chưa đăng» lẫn «mã hỏng», nên một nguồn
trễ làm đỏ mọi lượt và che lỗi khác.

- Mã thoát mới: 0 là mọi sản phẩm ổn, 3 là còn chờ nguồn, 1 là mã hỏng.
- Workflow đỏ với mọi mã khác 0 và 3. Mã 3 là cảnh báo vàng kèm bảng trạng thái từng sản phẩm.
- Sổ trễ thật vẫn đỏ ở `overdue-alarm.yml` sau 12 giờ; ngưỡng ấy không đổi.
- Bước ghi dự báo và bước học chuyển giao trước đây bỏ qua lỗi của chính nó (`continue-on-error`); nay hỏng là đỏ.

**Mỗi lượt mất 6,4 phút, phần lớn là việc thừa:**

| Việc | Trước | Sau |
|---|---:|---|
| Mở lại sổ kết quả khi khởi động | đọc bảng giải 4 150 lần, ~100 s | đọc một lần mỗi trò |
| Keno khi không có kỳ mới | 68 s | dưới 1 s |
| `vlm-forecast next` | ~100 s | bỏ: `vlm-update --once` đã làm đúng việc ấy |
| Phép kiểm trong lượt chạy | 6 s, kèm cài thư viện phát triển | bỏ: `vlm-ci.yml` chạy chúng ở mọi PR và mọi lần gộp |
| Dựng trang riêng của engine rồi lưu artifact | 25 s | bỏ: không ai dùng, trang Vietlott do `vietlott-results.yml` dựng |

Chạy trọn một lượt trên máy phiên làm việc với cùng trạng thái: `vlm-update --once` từ 219 s còn 101 s. Băm mọi tệp trong
`data/forecast` trước và sau `vlm-forecast next`: không tệp nào đổi, nên bước ấy thừa thật.

**Sổ dự báo bị ghi lặp.** 187/323 kỳ đích trong `ledger.jsonl` có hơn một dòng. 204/205 dòng thừa chỉ khác dấu giờ và chữ số
cuối của phép tính, vì mã băm tính trên số chưa làm tròn và mỗi CPU của máy chạy lệch bit cuối. Mỗi dòng thừa kéo theo một
commit dữ liệu và một lần dựng trang. Nay hai lần ghi chỉ khác nhiễu làm tròn được coi là một (`engine._same_issue`). Dòng cũ
giữ nguyên.

Phép kiểm: `vietlott/tests/test_vlm_updates.py`, `vietlott/tests/test_forecast.py`, `vietlott/tests/test_fast_mirror_gate.py`,
`tests/repo/test_vietlott_update_summary.py`. Mỗi phép kiểm mới đều đã thử hỏng có chủ ý và đều đỏ.
