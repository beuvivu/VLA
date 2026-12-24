# Vì sao kết quả về muộn, và cách chạy đúng giờ

## Vấn đề đo được

Lịch chạy (`schedule`) của GitHub Actions là **cố gắng tốt nhất**, không phải
cam kết. Trên kho này, độ trễ đo trực tiếp từ lịch sử chạy:

| Ngày | Cron đặt (UTC) | Chạy thật (UTC) | Trễ |
|---|---|---|---|
| 2026-09-01 | 11:00 | 15:26 | 4 giờ 26 |
| 2026-09-02 | 11:00 | 15:02 | 4 giờ 02 |
| 2026-09-03 | 11:00 | 14:57 | 3 giờ 57 |
| 2026-09-04 | 11:00 | 14:53 | 3 giờ 53 |
| 2026-09-05 | 11:00 | 13:39 | 2 giờ 39 |

Hệ quả: workflow `live-results.yml` đặt chạy lúc 18:00 giờ Việt Nam (trước kỳ
quay 18:15) nhưng thực tế khởi động lúc **20:39–22:26 giờ Việt Nam**. Khi đó kỳ
quay đã xong, nên vòng thăm dò lấy được kết quả hoàn tất ngay lần đầu rồi thoát
sau khoảng 20 giây. Dữ liệu vẫn đúng, nhưng về muộn vài tiếng và người xem
không bao giờ thấy các số hiện dần.

## Đã làm được gì trong kho

### Đo lại 05-10-2026 — chờ trong runner thay vì đuổi theo độ trễ

Đo trên 26 ngày (10-09 → 05-10-2026), lấy `created_at` của lần chạy trừ giờ
mốc:

| Mốc (UTC) | Trễ ngắn nhất | Trễ dài nhất |
|---|---|---|
| 00:15 (watchdog) | 4 giờ 16 | 5 giờ 33 |
| 06:37 (live-results) | 4 giờ 34 | 8 giờ 34 |
| 08:51 (daily_update) | 3 giờ 31 | 8 giờ 11 |

Ngày 05-10 không mốc nào của `daily_update.yml` nổ trong 7,7 giờ đầu: GitHub
còn bỏ mốc. Hệ quả của lịch cũ:

- `daily_update.yml` nổ lúc 19:00–23:30 giờ VN, **sau** hạn thăm dò 19:30, nên
  bộ thăm dò thoát mà không gọi nguồn lần nào.
- `live-results.yml` nổ khi kỳ quay đã xong; kỳ về kho lúc 18:58–20:51 giờ VN
  (trung vị ~20:00) chỉ nhờ lượt live ấy kích hoạt hoàn tất.

Ba thay đổi:

1. **Lượt đến sớm CHỜ trong runner.** `daily_update.yml` chờ tối đa 260 phút
   (timeout 350, dưới trần 360 của GitHub), `live-results.yml` chờ tối đa 240
   phút (timeout 315). Lượt nào nổ từ ~14:00 giờ VN đều thăm dò đúng 18:08–18:15.
2. **Mốc dời vào sáng sớm** (08:13–13:17 giờ VN), cách nhau ≤ 45 phút, để độ
   trễ 4–8 giờ đẩy chúng rơi vào buổi chiều. Với mọi độ trễ trong dải đo được,
   ít nhất BA mốc của mỗi workflow rơi vào khung chờ — dự phòng cho mốc bị bỏ.
   Mốc cuối của `daily_update.yml` (15:17 VN) vừa là lưới an toàn vừa lo
   trường hợp GitHub bỗng đúng giờ, và nổ trước nửa đêm VN kể cả ở độ trễ dài
   nhất đo được.
3. **Lượt nổ muộn vẫn thử một vòng.** Trước đây bộ thăm dò khởi động sau hạn
   19:30 thoát ngay; nay nó gọi nguồn một lần, lấy được kỳ đã xong thì kích
   hoạt hoàn tất luôn.

Mô phỏng trên chính 26 ngày đo: **26/26 ngày** thu được kỳ lúc 18:35 giờ VN.
`tests/repo/test_workflows.py` ghim phép tính ấy cùng bảng độ trễ — dải trễ trôi
thì đo lại, cập nhật `MEASURED_DELAYS`, và phép kiểm nói lịch còn đủ hay không.

Phút lẻ vẫn giữ: hàng đợi của GitHub dồn nặng nhất ở phút `:00` và `:30`.

### Đo lại 12-10-2026 — từ live xác minh tới trang "Kết quả hôm nay"

Lịch đã đúng giờ; độ trễ còn lại nằm TRONG `update-data.yml` (lượt 38243236688,
giờ VN):

| Mốc | Giờ | Ghi chú |
|---|---|---|
| Live xác minh, gọi update-data | 18:31:48 | `reason=live_verified` |
| Bắt đầu chờ kết quả chuẩn | 18:32:43 | sau checkout 28 s, cài đặt 19 s |
| `sync.py` lấy kỳ hôm nay | 18:35:33 | **quay khống ~3 phút**: `--cutoff 18:35` coi kỳ hôm nay chưa xong |
| Kết quả chuẩn có trong sổ | 18:36:02 | lấy thật 12 s, tám nguồn hỏi tuần tự |
| Pipeline thống kê/AI/ML | 18:36:06 → 18:40:44 | trang chủ chờ hết pipeline |
| Pages triển khai | 18:41:20 | **9,5 phút** sau khi live xác minh |

Tối ấy update-data còn chạy thêm năm lượt cho cùng kỳ (18:48 → 22:46): mỗi lượt
live-results thấy kỳ đã xác minh lại gọi `live_verified`. Mỗi lượt ~8 phút, và ba
trong năm lượt ấy viết lại `predict_next_loto_all_2026-10-13.csv` — dự báo đã công
bố cho kỳ sau — dù sổ kết quả không đổi một dòng (pipeline chưa tất định).

Ba thay đổi (13-10-2026):

1. **Lượt `live_verified` gọi `sync.py --cutoff 00:00`.** Live đã xác minh kỳ
   hôm nay, nên không chờ mốc 18:35; sổ chuẩn vẫn chỉ nhận kết quả đủ 27 giải
   từ trang theo ngày. Lượt lịch và phục hồi giữ 18:35. Cùng với chính sách
   một nguồn chính (`live-worker.md` mục 6), bước lấy còn một lượt gọi.
2. **Tách ba chặng.** Job `canonical` commit kết quả chuẩn; job
   `publish-results` dựng ngay trang chủ, sổ kết quả và soi cầu vị trí (~22 s đo
   trên đúng commit kết quả chuẩn 18:36 ngày 12-10) rồi triển khai Pages, song
   song với job `update` chạy pipeline đầy đủ. `deploy-pages` chờ cả hai nên
   bản đầy đủ luôn là bản sau cùng. Ước tính: trang chủ có kết quả ~2–3 phút
   sau khi live xác minh, thay vì 9,5 phút. Trong vài phút ấy phần dự báo trên
   trang chủ vẫn là dự báo đã công bố cho kỳ vừa quay.
3. **Không chạy lại pipeline cho kỳ đã xong.** Lượt `live_verified` tới khi kỳ
   hôm nay đã có trong sổ VÀ đã có `predict_next_{loto,de}_all_<ngày mai>.csv`
   thì guard trả `finalized=true` (`already-finalized`): bỏ `publish-results`
   và `update`, nhưng `deploy-pages` và hậu kiểm VẪN chạy lại — rẻ và lũy đẳng,
   vì hai tệp dự báo chỉ chứng minh phân tích đã xong, không chứng minh Pages
   hay hậu kiểm đã thành công. Pipeline hỏng giữa chừng thì chưa có dự báo kỳ
   sau, nên lượt gọi lại chạy đủ. Lượt gọi tay luôn chạy đủ.
4. **Không workflow nào khác đè trang vừa xuất bản.** Trang mà `publish-results` triển khai chỉ có
   trên Pages, chưa có trong git, tới khi `update` commit (~6 phút). Mọi lần triển khai tải lên NGUYÊN
   `docs/`, nên lần triển khai nào lấy `docs/` từ git trong khoảng ấy sẽ đè trang mới bằng trang kỳ
   trước. Ngày 18-11-2026 workflow trang Vietlott làm đúng như thế: `publish-results` triển khai
   18:35:52, Vietlott triển khai 18:38:33, `deploy-pages` của XSMB triển khai lại 18:41:09; trang chủ
   hiện kết quả hôm qua 2,5 phút. Từ 18-11-2026 `vietlott-results.yml` (1) đóng gói `docs/` của nhánh
   mặc định MỚI NHẤT chứ không phải bản lấy lúc job bắt đầu, và (2) nhường khi XSMB đang chốt kỳ — sổ
   chuẩn đã có kỳ D mà chưa có dự báo cho một kỳ sau D ở cả hai chế độ
   (`scripts/ops/pages_deploy_window.py`). `deploy-pages` của XSMB lấy commit mới nhất nên mang luôn
   trang Vietlott vừa commit. Cửa sổ kéo quá 60 phút thì pipeline XSMB đã kẹt; workflow Vietlott triển
   khai trở lại để trang của nó không đứng yên vô hạn (`tests/repo/test_pages_deploy_window.py`).
   Từ 09-12-2026 `regional-results.yml` đi qua đúng hai bước ấy, trùng từng chữ với bản của trang Vietlott. Phép kiểm buộc
   mọi workflow có `actions/deploy-pages` phải hoặc qua cửa sổ, hoặc được khai tên kèm lý do: `update-data.yml` là chính
   chuỗi XSMB; `pages.yml` chỉ chạy khi người đẩy `docs/`, vì lượt đẩy bằng `GITHUB_TOKEN` không kích hoạt workflow khác
   (`documentation/qa/2026-12-09-dong-bo-mien-hong.md`).
5. **Nguồn dự phòng còn hiện kỳ trước không chặn nguồn sau.** `Lottery.fetch`
   bỏ nguồn trả kết quả trùng khít kỳ đã lưu và hỏi nguồn kế tiếp; chỉ kết
   luận "không quay" khi mọi nguồn có kết quả đều trùng khít.

`tests/repo/test_finalization_timing.py` chạy nguyên các khối ấy lấy từ YAML.

### Đo lại 08-12-2026 — lịch Vietlott: mỗi dòng cron giữ tối đa một sự kiện chờ

`vlm-results.yml` từng đặt hai dòng lịch, tổng cộng 109 mốc mỗi ngày:

- `*/10 23,0-15 * * *`: mỗi 10 phút, từ 06:00 đến 22:59 giờ VN;
- `17 16-22 * * *`: mỗi giờ về đêm.

Số lượt `schedule` thật trong 13 ngày trọn 25-11 → 07-12-2026. Không workflow nào đổi lịch trong khoảng này. Đếm
theo từng ngày UTC thì nhiễu, vì độ trễ 13 giờ đẩy lượt sang ngày hôm sau, nên bảng dùng tổng:

| Workflow | Dòng cron | Mốc mỗi ngày | Lượt trong 13 ngày | Trung bình mỗi ngày | Tỉ lệ mốc nổ |
|---|---:|---:|---:|---:|---:|
| `vlm-results.yml` | 2 | 109 | 43 | 3,3 | 3% |
| `update-data.yml` | 9 | 9 | 99 | 7,6 | 85% |
| `live-results.yml` | 9 | 9 | 107 | 8,2 | 91% |
| `vietlott-results.yml` | 5 | 5 | 56 | 4,3 | 86% |
| `vlm-update.yml` | 2 | 2 | 24 | 1,8 | 92% |

Hai điều rút ra:

- **Một dòng cron giữ tối đa một sự kiện chờ, dù nó khớp bao nhiêu mốc.**
  - Dòng chỉ một giờ cố định thì gần như ngày nào cũng nổ đúng một lần, kể cả khi trễ.
  - Dòng khớp dày đặc chỉ nổ khoảng một lần sau mỗi chu kỳ trễ. Với độ trễ khoảng 13 giờ, mỗi dòng như thế nổ khoảng
    24/13 ≈ 1,8 lần mỗi ngày, hai dòng khoảng 3,7. Số đo là 3,3 lượt cho 109 mốc.
  - Các dòng khác nhau không bị gộp với nhau. Ví dụ ngày 08-12: chín dòng của `update-data.yml` (11:33 → 13:09 UTC
    ngày 07-12) nổ đủ chín lượt lúc 00:43 → 02:55 UTC, trễ 13 giờ 10 đến 13 giờ 46 phút; chín sự kiện cùng chờ.
  - GitHub không công bố cơ chế này; đây là suy ra từ số đo.
- **Độ trễ trôi theo thời gian:** tháng 10 đo được 4–8 giờ, nay khoảng 10–13 giờ. Vì vậy không thể đặt mốc để lượt
  chạy rơi đúng một giờ định trước trong ngày.

Từ 08-12-2026 `vlm-results.yml` có **48 dòng cron, mỗi dòng một giờ cố định**: `13 H * * *` và `43 H * * *`, với
H = 0…23.

- Các mốc cách nhau 30 phút suốt 24 giờ. Với độ trễ bất kỳ, các lượt vẫn rơi cách nhau khoảng 30 phút.
- Với tỉ lệ nổ 85–92% của các dòng cố định ở bảng trên, kỳ vọng khoảng 41–44 lượt mỗi ngày thay vì 3,3.
- Phút :13 và :43 tránh hai phút dồn nhất là :00 và :30.
- `tests/repo/test_vietlott_page_refresh.py` buộc hai điều:
  - mỗi dòng khớp đúng một lần mỗi ngày;
  - khoảng cách lớn nhất giữa hai mốc liền nhau, tính vòng qua nửa đêm, không quá 30 phút.

Hệ quả cần biết:

- **Pages triển khai nhiều hơn.** Mỗi lượt `vlm-results.yml` kết thúc đều kích hoạt `vietlott-results.yml`.
  Workflow này dựng lại trang Vietlott và triển khai Pages kể cả khi trang không đổi (khoảng 3 phút, gói `docs/`
  41 MB). Số lần triển khai tăng từ khoảng 20 lên khoảng 60 mỗi ngày, tức khoảng 2–3 lần mỗi giờ.
- **Lượt `vlm-update.yml` có thể bị huỷ khi đang chờ.**
  - `vlm-update.yml` dùng chung nhóm concurrency `vlm-vietlott-update` với `vlm-results.yml`.
  - Khi đã có một lượt đang chạy, GitHub chỉ giữ một lượt chờ, và lượt chờ mới thay lượt chờ cũ.
  - Vì vậy nếu `vlm-update.yml` đang chờ sau một lượt `vlm-results.yml` mà lại có lượt `vlm-results.yml` khác tới,
    lượt `vlm-update.yml` bị huỷ. Dòng lịch còn lại của nó chạy lại sau khoảng 12 giờ.
  - Từ 24-11 đến 08-12-2026, 0/28 lượt `vlm-update.yml` bị huỷ.
- **Bộ lập lịch ngoài vẫn là cách duy nhất để chạy đúng giờ.** Đến 11-12-2026, kho chưa nhận một lượt
  `repository_dispatch` nào (`actions/runs?event=repository_dispatch` trả `total_count` = 0). Mọi lượt
  `workflow_dispatch` đều do `github-actions[bot]` gọi. Nghĩa là chưa có lời gọi nào từ bên ngoài tới được kho.

### Đo lại 11-12-2026 — trễ 14–17 giờ, kỳ chốt nhờ may

- Chín mốc tối 10-12 của `update-data.yml` (11:33 → 13:09 UTC) nổ lúc 04:38 → 06:32 UTC ngày 11-12, trễ khoảng
  17 giờ. Chín mốc tối của `watchdog.yml` cũng trễ khoảng 17 giờ.
- Các mốc của `live-results.yml` trong ngày 10-12 trễ tăng dần, từ 14 giờ 03 phút (mốc 01:19 UTC) lên 17 giờ 13
  phút (mốc 11:07 UTC).
- Kỳ 10-12 được chốt lúc 21:25 giờ VN. Lượt chốt ấy do mốc `15 0 * * *` của `watchdog.yml` gọi `update-data.yml`;
  mốc này trễ 14 giờ 10 phút nên tình cờ rơi sau giờ quay.
- Kỳ 11-12 không có lượt nào trong tối: đến 20:10 giờ VN, sau 06:32 UTC không còn lượt XSMB nào được tạo.
- Nguyên nhân là một lỗ trong lịch. Mọi mốc XSMB (`live-results.yml`, `daily_update.yml`, `update-data.yml`,
  `watchdog.yml`) nằm trong 00:15 → 13:09 UTC. Khoảng 13:09 → 00:15 UTC (11 giờ) không có mốc nào. Trễ 17 giờ thì
  lỗ ấy rơi đúng vào 13:09 → 00:15 giờ VN, phủ trọn giờ quay và cả buổi tối.
- `live-results.yml` chờ trong runner tối đa 240 phút trước khung 18:08. Muốn bắt kỳ đúng giờ, lượt chạy phải được
  tạo trong 14:08 → 18:08 giờ VN. Với chín mốc cũ, điều đó chỉ xảy ra khi lịch trễ từ 2 đến 9 giờ. Trễ từ 10 giờ trở
  lên thì không lượt nào rơi vào khoảng ấy.

### Từ 11-12-2026 — `live-results.yml` chạy quanh ngày

- `live-results.yml` có **24 dòng cron, mỗi dòng một giờ cố định** (`23 H * * *`, H = 0…23), theo cùng cách đã làm
  với `vlm-results.yml`.
- Lịch GitHub trễ bao nhiêu thì cũng có ít nhất bốn lượt rơi vào khoảng chờ 14:08 → 18:08 giờ VN. Sau giờ quay, các
  lượt cách nhau không quá một giờ.
- Lượt rơi vào 00:00 → 14:08 giờ VN thoát ngay vì «quá sớm». Lượt tới khi sổ chuẩn `data/xsmb.csv` đã có kỳ hôm nay
  thì thoát trước khi thăm dò. Như vậy các lượt sau khi chốt không đẩy lại `live.json` và không gọi `update-data.yml`
  thêm lần nữa.
- `tests/repo/test_live_results_schedule.py` buộc ba điều:
  - mỗi dòng khớp đúng một lần mỗi ngày;
  - với mọi độ trễ từ 0 đến 24 giờ, ít nhất bốn lượt rơi vào khoảng chờ, đọc từ `window_start_min` và
    `max_wait_seconds` của chính workflow;
  - sau giờ quay không có khoảng trống quá một giờ.
- `tests/repo/test_workflow_shell_behaviour.py` chạy bước thăm dò với sổ chuẩn đã có hoặc chưa có kỳ hôm nay.
- Lịch quanh ngày vẫn phụ thuộc hàng đợi của GitHub. Kỳ có thể về trễ tới khoảng một giờ nếu lượt rơi vào khoảng chờ
  bị GitHub bỏ. Bộ lập lịch ngoài ở mục dưới vẫn là cách duy nhất chắc chắn đúng phút.

### Từ 15-12-2026 — `regional-results.yml` mỗi giờ một lượt

- Trước đó workflow chỉ có một dòng `25 13 * * *` (20:25 giờ VN). Từ 10-12 → 15-12-2026 nó chạy lúc 11:18, 13:40,
  13:37, 12:16, 11:27 và 17:53 giờ VN hôm sau, tức trễ 14 giờ 53 phút → 21 giờ 28 phút. Kết quả XSMT/XSMN vì thế về
  sau 17,5–24 giờ.
- Nay có **24 dòng cron, mỗi dòng một giờ cố định** (`51 H * * *`). Job `due` chỉ lấy `src/core` và `data/regions`
  (sparse checkout) rồi bỏ lượt hẹn giờ khi cả hai miền đã có ngày đích. Ngày đích là `core.regional_domain.required_date`,
  cùng luật với `regional_lottery.py --require-latest`: trước 18:00 giờ VN là hôm qua, sau đó là hôm nay. Lượt push và
  chạy tay luôn chạy đủ.
- `tests/repo/test_regional_results_schedule.py` buộc:
  - mỗi dòng khớp đúng một lần mỗi ngày;
  - với độ trễ 0–23 giờ, sau 18:00 giờ VN luôn có lượt trong vòng một giờ;
  - cổng `due` chỉ trả `run=false` cho lượt hẹn giờ khi cả hai tệp có ngày đích. Phép kiểm chạy bước ấy bằng bash.

### Từ 24-12-2026 — báo động khi một sổ quá hạn

`overdue-alarm.yml` có hai mốc mỗi ngày và đỏ khi một sổ kết quả thiếu kỳ đã quay quá 12 giờ, hoặc khi một workflow theo lịch
đỏ từ ba lượt liền và 12 giờ chưa có lượt xanh. Cách đọc khi nó đỏ:
[`../qa/2026-12-24-bao-dong-qua-han.md`](../qa/2026-12-24-bao-dong-qua-han.md).

### Từ 24-12-2026 — ngày nghỉ Tết đã khai

`data/non_draw_days.json` khai trước các ngày XSMB nghỉ. Trong những ngày ấy:

- `live-results.yml` không thăm dò từ 18:08. Lượt nào còn trong khung chờ thì đợi tới 18:45 rồi hỏi nguồn **một** lượt.
  Nguồn vẫn hiện kỳ trước thì lượt kết thúc xanh, kèm thông báo. Nguồn có đủ một kỳ mới thì lượt **đỏ**: lịch đã khai sai,
  phải gỡ ngày ấy khỏi danh sách rồi chạy tay `update-data.yml`.
- `daily_update.yml` không thăm dò; `watchdog.yml` không đòi nhịp live và không đòi kỳ của ngày nghỉ.
- `update-data.yml` lấy kỳ gần nhất đã quay làm đích, nên không đợi một kỳ không tồn tại.
- `vlm-results.yml` vẫn chạy: Lotto 5/35, Keno và Bingo18 quay cả ngày Tết. Mega, Power, Max 3D, Max 3D Pro nghỉ hai ngày,
  engine tự biết (`draws_on`). `regional-results.yml` không đổi: XSMT và XSMN quay mọi ngày.

Bốn workflow XSMB hỏi `core.time_policy`; không khối `run:` nào tự cộng một ngày
(`tests/repo/test_next_draw_has_one_source.py`). Chi tiết: `documentation/qa/2026-12-23-san-sang-tet-2027.md`.

## Cách chạy đúng giờ chắc chắn

Gọi `workflow_dispatch` từ một bộ lập lịch bên ngoài.

| Giờ Việt Nam | UTC | Workflow | Thân yêu cầu |
|---|---|---|---|
| 18:05 | 11:05 | `live-results.yml` | `{"ref":"main"}` |
| 18:35 | 11:35 | `update-data.yml` | `{"ref":"main","inputs":{"reason":"external-schedule"}}` |
| xem bảng Vietlott | | `vlm-results.yml` | `{"ref":"main"}` |

### Vì sao không dùng `repository_dispatch`

- Bản trước của mục này hướng dẫn gọi `POST /repos/beuvivu/VLA/dispatches` với token **Contents: read** và
  **Actions: write**.
- Theo bảng quyền fine-grained token của GitHub, điểm gọi ấy cần **Contents: write**. Token tạo theo bản trước bị
  từ chối mọi lần gọi (HTTP 403).
- Điểm gọi `POST /repos/beuvivu/VLA/actions/workflows/<tệp>/dispatches` chỉ cần **Actions: write**. Token
  Contents: write thì đẩy được mã vào kho; token Actions: write thì không.
- Ba workflow vẫn nhận `repository_dispatch` (`live-window`, `daily-finalize`, `vietlott-results`). Lời gọi cũ có
  token Contents: write vẫn chạy được.

### Bước 1 — tạo token

Tạo một fine-grained personal access token:

- Repository access: chỉ `beuvivu/VLA`.
- Repository permissions: **Actions: Read and write**. Không cần quyền nào khác.
- Đặt hạn và nhắc gia hạn. Token hết hạn thì lời gọi hỏng lặng lẽ, còn lịch của GitHub che mất triệu chứng.

### Bước 2 — thử token bằng tay trước

Chạy trong terminal của bạn:

```bash
curl -i -X POST \
  -H "Accept: application/vnd.github+json" \
  -H "Authorization: Bearer $GITHUB_TOKEN" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/beuvivu/VLA/actions/workflows/live-results.yml/dispatches \
  -d '{"ref":"main"}'
```

| Mã trả về | Nghĩa |
|---|---|
| `204` | Đúng. Tab Actions hiện lượt mới của workflow, người kích hoạt là chủ token |
| `401` | Token sai hoặc đã hết hạn |
| `403` | Token thiếu quyền Actions: write |
| `404` | Sai tên kho hoặc tên tệp, hoặc token không được cấp quyền vào kho này |
| `422` | Thân yêu cầu sai: thiếu `ref`, hoặc `inputs` có khoá workflow không khai |

Vietlott, sau từng khung quay, mỗi khung hai lần phòng nguồn đăng chậm:

| Giờ Việt Nam | UTC | Bắt kỳ |
|---|---|---|
| 13:15 và 13:35 | 06:15 và 06:35 | Lotto 5/35 13:00 |
| 18:40 và 19:05 | 11:40 và 12:05 | Mega 6/45, Power 6/55, Max 3D, Max 3D Pro 18:00 |
| 21:15 và 21:35 | 14:15 và 14:35 | Lotto 5/35 21:00 |

Chưa đặt các mốc này thì `vlm-results.yml` vẫn chạy ngay sau mỗi lượt `update-data.yml` (nối bằng
`workflow_run`), nên kỳ 18:00 không phải chờ lịch của GitHub. Đo 13–15/10/2026 trước khi có hai
đường này: lịch "mỗi 10 phút" của GitHub chạy cách nhau 1–5 giờ, kết quả Vietlott vào kho trễ
trung vị 5,6 giờ (Mega) đến 8,6 giờ (Lotto 5/35), có kỳ 34 giờ; dự báo Lotto kỳ 21:00 gần như
không bao giờ kịp ghi trước giờ quay.

### Bước 3 — chọn nơi chạy lệnh

Bất kỳ dịch vụ nào chạy đúng giờ đều được. Vài lựa chọn miễn phí:

* **cron-job.org** — URL như lệnh trên (đổi tên tệp workflow), phương thức POST, bốn header `Accept`,
  `Authorization`, `X-GitHub-Api-Version`, `Content-Type: application/json`, thân yêu cầu theo bảng, múi giờ
  `Asia/Ho_Chi_Minh`. Bật báo lỗi qua email, rồi bấm chạy thử và xác nhận nhận `204`.
* **Cloudflare Workers Cron Triggers** — viết một worker gọi `fetch` như trên.
* **Một máy chủ/VPS sẵn có** — thêm một dòng vào `crontab`.

Điểm chung: chúng chạy đúng phút đã đặt, không qua hàng đợi chia sẻ của GitHub.

## Cách kiểm chứng đã hết trễ

Sau khi nối bộ lập lịch ngoài, so giờ khởi động của workflow với giờ đã đặt:

```bash
gh api "repos/beuvivu/VLA/actions/runs?event=workflow_dispatch&per_page=20" \
  --jq '.workflow_runs[] | [.created_at, .name, .triggering_actor.login] | @tsv'
```

Lượt do bộ lập lịch ngoài gọi mang tên chủ token, không phải `github-actions[bot]`. Giờ tạo lượt nên lệch
giờ đã đặt dưới một phút.
