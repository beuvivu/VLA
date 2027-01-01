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

Bốn lượt đỏ của `ci.yml` và `vlm-ci.yml` là lỗi của chính các PR Dependabot đang chạy, không phải của `main`; nguyên nhân đã sửa ngày
01-01-2027 ([mỗi phiên bản khai ở một nơi](2027-01-01-mot-noi-khai-phien-ban.md)).
Phút ở bảng này tính từ lúc lượt bắt đầu tới lúc xong, bỏ các lượt bị huỷ.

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

## Phần 2: từ 28 xuống 13 tệp

### Workflow đã gỡ, và việc của nó nay ở đâu

| Đã gỡ | Vì sao thừa | Việc ấy nay ở đâu |
|---|---|---|
| `daily_update.yml` | thăm dò cùng một kỳ lần nữa sau `live-results.yml`, ngồi chờ trong máy ảo 265 phút mỗi ngày | `live-results.yml`; kỳ còn sót thì các mốc của `update-data.yml` |
| `watchdog.yml` | mười lượt mỗi ngày xem còn thiếu gì rồi gọi `update-data.yml` | cổng của chính `update-data.yml`; báo động ở `overdue-alarm.yml` |
| `post-finalization.yml` | cài lại thư viện để kiểm toán và đối soát nhánh `live` | job `reconcile` của `update-data.yml` |
| `daily_prediction.yml` | 12 lượt mỗi ngày cho một bước 45 giây | một bước của pipeline, sau `online_learning` |
| `vlm-update.yml` | từ 09-12, 5/44 lượt ghi được dữ liệu; mọi dòng là kỳ quay từ các nguồn mà `vlm-results.yml` cũng đọc | `vlm-results.yml` |
| `dashboard-refresh.yml` | dựng `DASHBOARD.md` khi trình dựng đổi | `update-data.yml` chạy khi `src/` đổi và dựng tệp ấy |
| `cache-purge.yml` | chạy lần cuối 28-11, hỏng 2/4 lần | nút xoá ở trang Actions → Caches của GitHub |
| `backfill-history.yml` | chạy lần cuối 16-09 | kỳ thiếu trong 365 ngày thì pipeline tự bù; xa hơn thì chạy tay `src/ingest/backfill_history.py` |
| `repo-growth.yml`, `dependency-audit.yml` | hai tệp, mỗi tệp một lượt mỗi tuần | `weekly-checks.yml` |
| bảy tệp `inspect-reference-*.yml` | cùng một khung, chỉ khác kịch bản | `inspect-reference.yml`, đầu vào `tool` |

Gỡ kèm vì không còn ai gọi: `src/ingest/fetch_results.py` và hai kịch bản xoá cache, canh giờ hẹn ngoài, cùng phép kiểm của chúng.
Không workflow nào còn nhận `repository_dispatch`: kho chưa từng nhận một lượt nào, còn bộ lập lịch ngoài dùng
`workflow_dispatch` như [`scheduling.md`](../operations/scheduling.md) hướng dẫn.

### Lượt không có việc thì thoát trước khi cài gì

- **`update-data.yml`** có tám mốc cách nhau 3 giờ thay cho chín mốc dồn trong 96 phút. `scripts/ops/finalization_due.py` trả lời
  «còn thiếu gì» bằng thư viện chuẩn, trước bước cài: thiếu kỳ, thiếu dự báo kỳ sau, hoặc nhánh `live` chưa đối soát.
- **`vlm-results.yml`** giữ 48 mốc nhưng thêm job `due`. Lượt trước để lại giờ hẹn của từng sản phẩm; chưa sản phẩm nào tới giờ
  thì lượt kết thúc. Ngoài khung quay giờ hẹn là 2 giờ thay vì 1 giờ, và dừng ở đúng lúc khung quay mở hay kỳ đến hạn. Lượt có
  việc cập nhật mọi sản phẩm cùng lúc: mô phỏng cho thấy nếu không làm thế, giờ hẹn của bảy sản phẩm trôi khỏi nhau và gần như
  mốc nào cũng có việc.
- **`vietlott-results.yml`** chỉ chạy khi `vlm-results.yml` vừa commit dữ liệu. Trước đó khoảng 80% lượt không đổi gì.

Mô phỏng nhịp Vietlott mới trên 337 giờ nổ thật của tuần 24 → 30-12: 15,6 lượt có việc mỗi ngày (12–19). Kỳ 18:00 vào kho trung
bình 20 phút sau khi nguồn đăng, chậm nhất 48 phút; Lotto 5/35 chậm nhất 89 phút; Keno và Bingo18 chậm nhất 135 phút.

### Bớt việc trong từng lượt

- Job `canonical` và `update` lấy bản nông thay vì cả lịch sử: bước lấy mã từng mất 53 và 48 giây.
- `push_generated_site.py` không còn kéo trọn lịch sử trước khi rebase. Bước đẩy của `regional-results.yml` từng mất 113 giây
  vì thế. Phép kiểm chạy thật trên bản clone `--depth=1` có nhánh đích đã đi trước.
- `codeql.yml` bỏ bước dựng tay mà ngôn ngữ của kho không dùng tới.
- `update-data.yml` chỉ chạy theo `requirements.txt`, tệp duy nhất nó cài. Bộ lọc cũ `requirements*.txt` và `pyproject.toml` làm một
  thay đổi chỉ dành cho phép kiểm (PR #300) kéo theo cả pipeline 11 phút.

### Lỗi tìm thấy và đã sửa

1. **Chạy lại cả pipeline cho kỳ hôm qua.** Kỳ hôm nay thường vào sổ từ ~18:18. Một lượt hẹn giờ hay đẩy mã rơi vào khoảng từ
   lúc ấy tới 18:35 vẫn lấy kỳ hôm qua làm đích, coi là thiếu và tính lại mọi thứ. Nay sổ đã có kỳ hôm nay thì đích là kỳ ấy.
2. **Đối soát có thể đè bảng đang quay.** Lượt đối soát kỳ hôm qua chạy trong giờ quay ghi ảnh chụp hôm qua lên nhánh `live`. Nay
   nó so ngày trước và không đè kỳ mới hơn.
3. **`workflow_run` không nổ sau lượt chốt tối.** Lượt ấy do `GITHUB_TOKEN` gọi, và GitHub không nối tiếp sau những lượt như
   vậy: 0/28 lượt, so với 81/81 lượt đẩy mã và hẹn giờ. Dự đoán hằng ngày của kỳ sau vì thế phải chờ mốc hẹn giờ riêng. Nay nó
   là một bước của pipeline.
4. **Cổng bỏ lượt che chuỗi đỏ.** Lượt xanh vì «chưa tới giờ hẹn» cắt ngang chuỗi đỏ mà `overdue-alarm.yml` đếm. Nay lượt hỏng
   bỏ mọi giờ hẹn, nên mốc kế tiếp chạy thật.
5. **Dải chọn bừa nhảy khi chạy lại.** Lượt chạy lại sáng 31-12 trên cùng dữ liệu vẫn commit `board_record/record.json`. Dải của
   «Thành tích qua các kỳ đã quay» so các đường mô phỏng sau khi đã trừ kỳ vọng, nên hai đường bằng nhau lệch nhau ở bit cuối và
   sai số làm tròn quyết định đường nào nằm trong dải: lệch một bit ở xác suất nền làm dải nhảy tới 3 mục ở hơn 100 ô. Nay các
   đường được so theo số NGUYÊN mục trúng, và lệch một bit không đổi ô nào. So với bản đang công bố chỉ dải đổi (tối đa 3 mục);
   số trúng, p và kết luận giữ nguyên.
6. **Dự đoán hằng ngày khác nhau theo CPU.** Cùng dữ liệu trên ba kiểu lệnh CPU, `lift` lệch tới 3,2·10⁻⁸, trên mức 10⁻⁹ mà
   pipeline bỏ qua. Bước ấy nay giữ nguyên tệp khi kỳ đích và con số không đổi quá 10⁻⁸, đúng ngưỡng của workflow cũ.

### Số lượt và số phút, đo thật

Lượt / phút mỗi ngày trên `main`. Phút là thời gian các job thật sự chạy cộng lại, đo cùng một cách cho cả hai cột.

| Workflow | Trước, 26 → 30-12 | Sau, 20:00 31-12 → 20:00 01-01 |
|---|---:|---:|
| `vlm-results.yml` | 57 / 336 | 47 / 40 |
| `vietlott-results.yml` | 64,2 / 118 | 10 / 19 |
| Năm workflow hằng ngày đã gỡ: `daily_update.yml`, `watchdog.yml`, `daily_prediction.yml`, `vlm-update.yml`, `post-finalization.yml` | 34,6 / 274 | 0 / 0 |
| `update-data.yml` | 13,4 / 24 | 10 / 14 |
| `regional-results.yml` | 23,6 / 6 | 23 / 4 |
| `overdue-alarm.yml` | 2 / 1 | 2 / 1 |
| Việc kiểm hằng tuần | 0,8 / 1 | 0 / 0 |
| `live-results.yml`, gần hết là chờ khung quay | 23,8 / 235 | 24 / 263 |
| **Cộng** | **219 / 995** | **116 / 341** |

Bỏ `live-results.yml` ra, vì nó chờ sẵn để kỳ về đúng giờ, thì từ 196 lượt và 760 phút còn 92 lượt và 78 phút. Lượt đỏ: 276 trong
năm ngày trước, không lượt nào trong 24 giờ sau. CI, CodeQL và Dependabot không tính ở đây vì chúng chạy theo số PR.

Phép kiểm chính: `tests/repo/test_finalization_timing.py`, `tests/repo/test_workflow_shell_behaviour.py`,
`tests/repo/test_vietlott_page_refresh.py`, `tests/repo/test_reference_workflow.py`, `tests/repo/test_workflow_map.py`,
`tests/pipeline/test_daily_prediction_step.py`, `tests/forecast/test_daily_prediction.py`, `vietlott/tests/test_updates_due.py`,
`vietlott/tests/test_vlm_updates.py`. Đã thử 91 chỗ hỏng có chủ ý: 90 chỗ đỏ, chỗ còn lại là thay đổi tương đương (dò thêm một
bước 5 phút trước giờ hiện tại). Lần thử đầu lọt hai chỗ, và cả hai đã có phép kiểm: cài thư viện dù cổng nói không có việc, và
bộ cập nhật không dùng giờ hẹn dừng ở lúc mở khung quay.

Kho công khai nên phút chạy không tốn tiền. Cái lợi là trang Actions chỉ còn lượt có nghĩa, và một dòng đỏ là một lỗi thật.

### Không làm

- Không nới ngưỡng của `overdue-alarm.yml`, không giảm 24 mốc của `live-results.yml`, không bỏ cổng kiểm Bingo18.
- Không xoá lịch sử chạy của workflow đã gỡ. GitHub đánh dấu chúng là đã xoá ngay lúc gộp và thôi liệt kê; lượt chạy cũ vẫn
  xem được. Danh sách còn hai tên cũ, `prepare-vietlott-navigation.yml` và `ui-remediation-build.yml`: mỗi tên có hai lượt trên
  một nhánh cũ, tệp không còn ở nhánh ấy nên chúng không chạy được nữa.

## Phần 3: CI ngắn đi khoảng 40%, đủ số phép kiểm

Job «Kiểm thử thống kê, AI/ML và quy trình nghiên cứu» của `ci.yml` dành phần lớn thời gian cho `pytest` chạy tuần tự trên một
lõi, trong khi máy của GitHub có bốn lõi.

`release_check.sh` nay chạy `python -m pytest -q -n auto --dist loadfile` (`pytest-xdist` ghim trong `requirements-dev.txt`). Mỗi
tệp phép kiểm nằm trọn trong một tiến trình, nên dữ liệu dùng chung trong tệp chỉ dựng một lần và thứ tự trong tệp giữ nguyên.

| Lượt | Máy | Phép kiểm | `pytest` | Cả job |
|---|---|---:|---:|---:|
| CI tuần tự, 23 lượt xanh 25 → 31-12 | GitHub, bốn lõi | 5 315–5 548 xanh | 10,6–18,6 phút, giữa 13,4 | 14,7–24,8 phút, giữa 18,6 |
| CI bốn tiến trình, năm lượt đầu ngày 31-12 | GitHub, bốn lõi | 5 317–5 341 xanh | 4,6–8,9 phút, giữa 6,1 | 8,7–14,9 phút, giữa 11,1 |
| Bốn tiến trình, bốn lượt | phiên làm việc, bốn lõi | xanh hết mỗi lượt | 244–266 s | |
| Tám tiến trình trên bốn lõi, để ép máy bận gấp đôi | phiên làm việc | 5 315 xanh | 272 s | |

Máy của GitHub nhanh chậm khác nhau gần hai lần, trước cũng như sau, nên so bằng số ở giữa của nhiều lượt chứ không bằng hai lượt lẻ.

Ba rủi ro đã kiểm:

- **Hai tiến trình thấy hai danh sách phép kiểm khác nhau.** Thứ tự gom trùng khít dưới 12 hạt giống băm; lệch thì xdist tự đỏ.
- **Hai phép kiểm ghi cùng một tệp.** Không tệp nào trong kho bị chạm tới (mtime, ctime) trong ba lượt chạy.
- **Phép kiểm bị bỏ qua lọt lưới.** `test_a_skip_fails_the_run_only_where_ci_forbids_it` chạy cả tuần tự lẫn bằng đúng tham số
  đọc từ `release_check.sh`. Bốn chỗ hỏng có chủ ý đều đỏ: tách một tệp ra nhiều tiến trình, bỏ một nhóm phép kiểm, và gỡ từng
  móc cấm bỏ qua.

## Vòng thật đầu tiên: tối 31-12-2026

| Giờ VN | Việc |
|---|---|
| 15:01 | `live-results.yml` vào chỗ, chờ khung quay |
| 18:32:35 | đủ 27 giải, gọi `update-data.yml` |
| 18:33:24 | kết quả chuẩn vào `main` |
| 18:34:36 | trang chủ và sổ kết quả lên trang thật |
| 18:39:46 | phân tích và dự báo kỳ 01-01 vào `main` |
| 18:40:20 | lần triển khai bản đầy đủ hỏng, lượt chạy vẫn báo xanh |
| 18:41:58 | lượt `live_verified` thứ hai triển khai xong bản đầy đủ |
| 18:42:03 | trang Miền Trung/Miền Nam có kỳ 31-12, đủ 3 đài mỗi miền, đọc bằng bộ đọc ngày mới |
| 18:42:17 | nhánh `live` đối soát xong |
| 19:15:33 | trang Vietlott có Power 6/55 #1444 và Max 3D Pro #825 |

Cổng bỏ lượt chạy đúng: từ 14:28 tới 18:00, bốn lượt `vlm-results.yml` và ba lượt `regional-results.yml` không có việc dừng sau 5–6
giây.

### Lần triển khai hỏng bị che

Job `deploy-pages` đặt `continue-on-error: true`, nên trang không lên mà lượt chạy vẫn xanh. Đếm lại từ 01-12:

| Job của `update-data.yml` | Số lần triển khai | Hỏng |
|---|---:|---:|
| `deploy-pages`, bản đầy đủ | 123 | 16 |
| `publish-results`, bản kết quả nhanh | 75 | 5 |

7/27 buổi tối có ít nhất một lần hỏng trong khoảng 18–20 giờ. 20/21 lần cùng một lỗi: `No artifacts named "github-pages-1" were found`,
dù gói vừa tải lên xong chưa đầy một giây. GitHub chưa kịp hiện gói mới trong danh sách. Trang Vietlott triển khai ở một job
riêng, sớm nhất 6 giây sau khi đóng gói, và không hỏng lần nào trong 941 lần.

Trước đây trang tự lành nhờ lần triển khai kế tiếp, nhiều nhất là của `vietlott-results.yml`: 18/21 lần có bản mới trong 12 phút, hai
lần khoảng nửa giờ, riêng đêm 04-12 là 4 giờ 46 phút. Phần 2 đã giảm workflow ấy từ khoảng 60 còn nhiều nhất 17 lượt mỗi ngày, nên
lỗi này để nguyên sẽ làm trang cũ nằm lâu hơn.

Đã sửa ở cả bốn job vừa đóng gói vừa triển khai (`update-data.yml` hai job, `regional-results.yml`, `pages.yml`):

- Lần đầu hỏng thì chờ 15 giây rồi triển khai lại đúng gói ấy.
- Hỏng cả hai lần thì job đỏ, và `deploy-pages` không còn che lỗi. Chỉ `publish-results` vẫn được che, vì `deploy-pages` của cùng
  lượt triển khai lại sau đó vài phút.

`tests/repo/test_pages_deploy_retry.py` diễn lại từng job với kết quả hỏng hay xong của mỗi lần triển khai. Tám chỗ hỏng có chủ ý
đều bị bắt: bỏ bước thử lại, che cả hai lần, thử lại ngay, luôn làm hai lần, dừng ở lần đầu, triển khai gói khác, che cả job, mất
địa chỉ trang.

Đọc nhật ký 70 job trong các lượt xanh của bảy workflow vận hành từ lúc gộp: đây là lỗi duy nhất bị giấu.

### 24 giờ sau khi sửa

Từ 20:00 ngày 31-12 tới 20:00 ngày 01-01, một ngày không gộp mã nào:

- 14 lần triển khai trang đều xong ngay lần đầu, nên bước thử lại chưa phải dùng ngoài thật.
- Bảy lượt hẹn giờ của `update-data.yml` không có việc dừng sau 7–14 giây. `vlm-results.yml` có 15 lượt có việc trong 47 lượt; mô
  phỏng ở phần 2 cho 15,6.
- `overdue-alarm.yml` xanh cả hai lượt.
- Nhật ký của cả 150 job không có dòng lỗi hay cảnh báo nào.
- Mười một trang chính so với `docs/` trên `main` tối 01-01: trùng từng byte.
