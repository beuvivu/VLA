# Sổ Mega 6/45 lệch mã kỳ từ #1598 — chốt chặn lịch quay và đính chính một lần (14-12-2026)

## Hiện tượng

Sổ kết quả Mega 6/45 của VLA (`vietlott/data/results/results.jsonl` và kho DuckDB trong cache `vqe-state-*`) có đuôi sai:

| Mã kỳ | Sổ VLA | Nguồn ghi | Đúng (hai nguồn độc lập) |
| --- | --- | --- | --- |
| 1597 | 04-12 · 13 23 30 32 33 40 | github_mirror | 04-12 · 13 23 30 32 33 40 |
| 1598 | 04-12 · 13 23 30 32 33 40 (lặp cả jackpot) | xskt | 06-12 · 14 26 27 29 30 39 |
| 1599 | 06-12 · 14 26 27 29 30 39 | xskt | 09-12 · 20 22 30 33 34 44 |
| 1600 | 09-12 · 20 22 30 33 34 44 | xskt | 11-12 · 3 8 9 13 15 38 |
| 1601 | 13-12 · 15 29 33 37 42 43 | github_mirror | 13-12 · 15 29 33 37 42 43 |

Kỳ 11-12 vắng hẳn. Từ #1598 tới #1600, mã kỳ bị dời trễ một kỳ.

## Nguyên nhân

- **xskt đánh số sai.** vietlott.vn chặn runner, nên đường `auto` lấy kỳ mới từ các nguồn dự phòng. Trong `fallback_order`, xskt đứng trước github_mirror, và xskt đã đánh số kỳ 04-12 thành #1598.
- **Không bước nào xét ngày.** `FallbackDrawSource` giữ ứng viên ĐẦU TIÊN cho mỗi mã kỳ (`pending.setdefault`). `SyncPipeline` không xét ngày, nên một kỳ quay hai lần trong cùng một ngày vẫn vào sổ.
- **Sai không tự sửa được.** Khi github_mirror có số đúng, kỳ đã lưu không được sửa, vì chỉ `--full` từ vietlott.vn mới được sửa kỳ đã lưu (luật 15-11-2026). Luật ấy đúng, nhưng nguồn chính thức không với tới được, nên sai đứng yên.

## Đối chiếu

Đối chiếu ngày 14-12-2026 với hai nơi ghi độc lập, có nguồn gốc khác nhau:

- **`vietvudanh/vietlott-data`**, tệp `data/power645.jsonl`, lấy từ vietlott.vn. Khớp #1597 → #1601 như cột «Đúng».
- **`NhanAZ-Data/vietlott-data-collector`**, tệp `datasets/draws/mega645/all.csv` (`data_source` minh ngọc). Khớp #1598 → #1600 như cột «Đúng». Lúc đối chiếu, nơi này chưa có kỳ 13-12.

## Sửa

1. **Luật lịch quay** (`vietlott_engine.crawler.plausibility`).
   - Một kỳ phải rơi vào thứ có quay (`GameSpec.draw_weekdays`).
   - Từ kỳ `a` tới kỳ `b`, hiệu mã kỳ không được vượt số lượt quay theo lịch trong khoảng `(ngày a, ngày b]`: `draws_per_day` × số ngày có quay, cộng `draws_per_day − 1` lượt còn lại của ngày `a`.
   - Kỳ huỷ (Tết) chỉ làm số lượt theo lịch lớn hơn hiệu mã kỳ, nên không bị bắt nhầm.
   - Đo trên dữ liệu đi kèm cộng đuôi của nơi ghi thứ nhất: **0 vi phạm** trên 1 601 kỳ Mega (20-07-2016 → 13-12-2026), 1 405 kỳ Power 6/55 và 920 kỳ Lotto 5/35. Luật bắt được cả hai kỳ sai của sổ: #1598 ngày 04-12 sau #1597 ngày 04-12, và #1599 ngày 06-12.
2. **Chọn nguồn theo lịch.** `FallbackDrawSource` giữ mọi ứng viên của mỗi mã kỳ và lấy ứng viên đầu tiên hợp lịch với kỳ liền trước. Với mã kỳ đầu tiên, kỳ liền trước là kỳ đã lưu: `SyncPipeline` đặt nó vào `source.anchor`.
   - Không nguồn nào hợp lịch thì lượt đồng bộ báo `SourceError` («no source gives a #N that fits the draw calendar…»). Workflow đỏ, sổ không nhận số sai.
3. **Lọc trong `SyncPipeline`.** Kỳ trái lịch so với kỳ đã lưu (hoặc đã nhận trong lượt) liền trước và liền sau bị loại, và ghi vào `SyncReport.implausible_ids`. `--full` từ nguồn có thẩm quyền (`vietlott`, `correction`) được miễn.
4. **Kênh đính chính** `vietlott/data/seed/corrections.json`, nạp qua `crawler.corrections.load_corrections`.
   - **Điều kiện của mỗi mục:**
     - có lý do và ngày đăng ký;
     - có ít nhất HAI nguồn độc lập, mỗi nguồn kèm địa chỉ https và ngày kiểm;
     - cả dãy đính chính phải hợp lịch.
     - Tệp sai khuôn thì không nạp.
   - **Áp lúc khởi động.** `vlm.updates.service.apply_corrections` chạy trong `replay_results`, hai lần: trước khi đọc nhật ký (để cache cũ khớp nhật ký đã sửa, không sinh `replay_conflicts`) và sau khi đọc (để nhật ký cũ vừa nạp vào kho trống được sửa).
   - **Phạm vi.** Đính chính CHỈ sửa kỳ đã có trong kho. Nó không chèn kỳ mới và không đè kỳ mang nhãn `vietlott`. Nếu bản chính thức khác đính chính, bản chính thức thắng.
   - **Mỗi kỳ sửa:**
     - ghi một dòng vào nhật ký, qua cùng cơ chế `pending` của `sync_matrix`;
     - xoá jackpot và bảng giải cũ, vì đó là của kỳ khác.
5. **Sổ dự báo thống kê** (`forecast.engine`).
   - **Chấm theo kỳ đích.** Phiếu được chấm với kỳ quay ĐÚNG vào ngày của `target_draw_time`. Mã kỳ chỉ dùng khi ngày khớp.
   - **Khi mã kỳ lệch ngày:** lấy kỳ duy nhất của ngày đích, với điều kiện kỳ ấy sau `based_on_date`.
   - **Khi ngày đích không có kỳ:** kỳ bị hoãn (mã kỳ ở ngày sau) vẫn được chấm. Kỳ trước ngày đích không bao giờ được dùng.
   - **Chấm lại.** Điểm cũ trỏ sai kỳ được chấm lại khi chạy lại.
   - **Bảng thành tích** đếm một phiếu cho mỗi giờ quay đích. Mã kỳ không còn là khoá đếm, nên hai phiếu cùng nhắm 06-12 không bị đếm hai lần.

## Mô phỏng trên dữ liệu thật

Mô phỏng chạy trên bản sao `vietlott/data` của main 9c2ec2e0, theo hai kịch bản: kho trống, và kho cache đã sai như trên CI.

- **Kho:** #1597 04-12, #1598 06-12, #1599 09-12, #1600 11-12, #1601 13-12.
  - Ba kỳ sửa mang nhãn `correction`, jackpot trống.
  - #1597 giữ jackpot 31 440 357 500.
- **Nhật ký:** thêm đúng 3 dòng. Lần khởi động thứ hai không thêm dòng nào và không có `replay_conflicts`.
- **Sổ thống kê:** chấm lại 5 phiếu:
  - #1598 → kỳ 06-12;
  - hai phiếu #1599 nhắm 06-12 → #1598;
  - #1600 nhắm 09-12 → #1599;
  - #1601 nhắm 11-12 → #1600.
- **Bảng thành tích Mega:**

  | | Phiếu ghi | Đã chấm | Trùng / kỳ vọng ngẫu nhiên |
  | --- | --- | --- | --- |
  | Trước | 32 | 31 | 16 / 24,8 |
  | Sau | 31 | 30 | 17 / 24,0 |

  Phiếu #1598 trước đây bị chấm với chính kỳ 04-12 mà nó dựa vào.
- **ML:** `vlm-forecast next` chạy bình thường trên dữ liệu đã sửa.
  - Lịch sử đổi, nên mô hình Mega nhận `history_revised` và học lại. Bằng chứng live của nó bắt đầu lại; trước đó có 0 kỳ chấm theo chính sách hiện tại.
  - Hai phiếu ML nhắm 06-12 (#1598) và 11-12 (#1601) chưa từng được chấm, vì sổ ML đã có chốt ngày.

## Kiểm thử

- **Phép kiểm mới:** `vietlott/tests/test_draw_corrections.py` có 25 phép kiểm.
  - Luật lịch được kiểm trên toàn bộ dữ liệu đi kèm của ba trò chơi.
  - Đoạn đuôi thật của sự cố được dựng lại.
- **Đột biến:** 22/22 đột biến làm phép kiểm đỏ (tắt luật, bỏ kiểm thứ, đếm ngày lịch thay ngày quay, bỏ neo, bỏ lọc, bỏ miễn trừ chính thức, một nguồn là đủ, đính chính được chèn kỳ, đè bản chính thức, bỏ một trong hai lần áp, giữ jackpot, không ghi nhật ký, chấm theo mã kỳ, bỏ chốt `based_on_date`, bỏ nhánh kỳ hoãn, không chấm lại, giữ điểm trước ngày đích, đếm thành tích theo mã kỳ).
- **Fixture cũ:** bảy fixture cũ dùng ngày giả cách đều (thứ Sáu → thứ Bảy, thứ Ba với Mega) nay dùng đúng ngày quay của trò chơi.

## Còn lại

- **Jackpot của #1598 có thể trống lâu.** Bước tài chính chỉ lấy lại 3 kỳ gần nhất, nên jackpot của #1599 và #1600 sẽ được điền lại, còn #1598 thì có thể không.
- **Khi vietlott.vn mở lại cho runner,** `--full` chính thức sẽ thay ba mục đính chính, vì kỳ nhãn `vietlott` thắng.
- **Thêm đính chính về sau** thì thêm mục vào `corrections.json`, kèm hai nguồn. Đừng sửa thẳng nhật ký hay cache.
