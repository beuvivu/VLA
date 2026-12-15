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

## Sau khi gộp (14-12-2026)

- **Lượt cập nhật đầu tiên trên main** (08:25 giờ VN) ghi ba dòng đính chính vào nhật ký, rồi điền lại tiền Jackpot cho CẢ ba kỳ: #1598 36 187 252 500 đ, #1599 41 570 628 000 đ, #1600 46 646 799 500 đ. Bản ghi cuối của mỗi kỳ vẫn mang nhãn `correction`.
- **Sổ thống kê** chấm lại đúng năm phiếu như phần trên.
- **Nguồn xskt tự từ chối** trong lượt ấy («trang đưa hai kết quả khác nhau» cho #1600) và máy chuyển sang nguồn kế tiếp. Mega báo `caught_up`, không lỗi.
- **Trang Mega 6/45 vẫn lệch với sổ.** Bảng đối chiếu (`vlm.web.dashboard`) ghép phiếu với kỳ theo MÃ, nên ba phiếu (ghi #1599 · 06/12, #1600 · 09/12, #1601 · 11/12) hiện «Lệch ngày» và không vào tỷ lệ. Trước bản sửa, chúng bị chấm với bộ số sai.

- **Bộ kiểm engine sẽ đỏ trên main.** `hit_benchmark.load_frozen_series` so mỗi dòng nhật ký với dòng TRƯỚC nó của cùng kỳ, không chỉ với seed. Khi nhật ký có dòng đính chính, #1598 báo «nhật ký mâu thuẫn seed» dù seed chỉ tới #1569. CI của PR #254 xanh vì lúc ấy nhật ký chưa có dòng đính chính, và commit dữ liệu sau gộp mang `[skip ci]`. Benchmark chỉ chạy bằng tay (`vietlott/scripts/hit_benchmark.py`), nên vận hành không bị ảnh hưởng.

### Nhật ký: dòng sau cùng thắng ở mọi trình đọc

- **`load_frozen_series`** nay đọc nhật ký như `updates.service` và bảng đối chiếu: dòng sau cùng của mỗi kỳ thắng, rồi so với seed. Kỳ đã có trong seed mà nhật ký nói khác thì vẫn dừng.
- **Lịch sử đóng băng không đổi:** kỳ #1–#1574 giữ nguyên, nên `history_sha256` của giao thức đăng ký 13-10-2026 không đổi.
- **Phép kiểm:** `test_the_last_journal_record_of_a_draw_is_the_one_the_benchmark_reads` chèn một dòng sai TRƯỚC lần ghi đầu, rồi SAU lần ghi cuối của một kỳ #1570–#1574. Bỏ bản sửa thì cả hai trường hợp và phép kiểm trên dữ liệu thật đều đỏ.

### Bảng đối chiếu theo ngày kỳ đích

- **`target_draw`** chọn kỳ theo đúng luật của sổ (`_target_index`):
  - mã kỳ khi ngày khớp;
  - kỳ duy nhất của ngày đích, nếu ngày ấy sau `based_on_date`;
  - kỳ theo mã nếu nó muộn hơn ngày đích và ngày đích không có kỳ nào.
- **Mỗi kỳ một phiếu:** phiếu ML trước, rồi phiếu ghi sớm nhất, như bảng thành tích đếm một phiếu mỗi giờ quay.
- **Phiếu chấm theo ngày mang `issued_target`.** Trang in «Phiếu ghi #…» dưới mã kỳ, kèm ngày nếu ngày cũng khác.
- **Giữ kỳ của mọi ngày đích.** `_load_results` chỉ giữ 40 kỳ gần nhất cộng kỳ mang mã của phiếu. Phiếu ghi sai mã mà kỳ thật đã rơi khỏi cửa sổ thì nhánh «kỳ hoãn» chấm nó với kỳ mang mã ấy, tức đúng lỗi vừa sửa. Kỳ có ngày là ngày đích của một phiếu nay được giữ, kể cả khi một nguồn sau mới sửa ngày của nó.
- **Phiếu không ghép được mà mã kỳ đã có** vẫn hiện «Lệch ngày», để không giấu phiếu cần kiểm tra.

| Mega 6/45 trên dữ liệu thật | Trước | Sau |
| --- | --- | --- |
| Phiếu ghi #1601 · 11/12 | Lệch ngày | Chấm với #1600 · 0 số trùng |
| Phiếu ghi #1600 · 09/12 | Lệch ngày | Chấm với #1599 · ba vé trùng 2 số |
| Phiếu ghi #1599 · 06/12 | Lệch ngày | Bỏ, vì phiếu ghi #1598 · 06/12 có trước |

Năm sản phẩm còn lại và danh sách cảnh báo giữ nguyên từng dòng.

- **Phép kiểm:**
  - Ba phép kiểm mới trong `vietlott/tests/test_vlm_dashboard.py`. Phép kiểm cửa sổ 40 kỳ chạy với ba thứ tự nạp tệp: không sửa, sửa trước, sửa sau.
  - Một phép kiểm trang trong `tests/pages/test_vietlott_results.py`.
- **Đột biến:** 12/12 đột biến làm phép kiểm đỏ:
  - bỏ khử trùng phiếu;
  - bỏ nhánh cùng ngày;
  - bỏ chốt `based_on_date`;
  - bỏ nhánh kỳ hoãn;
  - bỏ giữ ngày đích;
  - bỏ kiểm khi rút khỏi cửa sổ;
  - bỏ chặn bỏ qua sớm;
  - không ghi `issued_target`;
  - không truyền ngày đích;
  - bỏ khớp theo mã khi cùng ngày;
  - trang không in ghi chú;
  - trang luôn in ngày.

## Còn lại

- **Khi vietlott.vn mở lại cho runner,** `--full` chính thức sẽ thay ba mục đính chính, vì kỳ nhãn `vietlott` thắng.
- **Thêm đính chính về sau** thì thêm mục vào `corrections.json`, kèm hai nguồn. Đừng sửa thẳng nhật ký hay cache.

## Theo dõi 15-12-2026 — xskt tự mâu thuẫn ở kỳ đã lưu

- **Hiện tượng.** Sau đợt đánh số sai, trang Mega của xskt có hai bảng khác nhau cùng mang mã #1600 (09-12 và 11-12). `parse_page` gặp một mã kỳ có hai kết quả thì loại CẢ trang («mega645 #1600: trang đưa hai kết quả khác nhau»). Vì thế, mọi lượt Mega từ đó chỉ còn kho cộng đồng làm dự phòng. Lượt 13-12 lúc 20:31 ghi rõ lỗi này, và kỳ #1601 vào sổ lúc 20:35 qua `github_mirror`.
- **Sửa.** `parse_page` nhận `since_id`:
  - Mâu thuẫn ở kỳ không mới hơn `since_id` là kỳ đã lưu. Kỳ ấy đằng nào cũng bị lọc khỏi lượt lấy, nên chỉ ghi vào `rejected`.
  - Mâu thuẫn ở kỳ cần lấy, hoặc khi không có cursor, vẫn làm nguồn hỏng như cũ.
  - Kỳ mới từ xskt vẫn phải qua luật lịch quay (neo vào kỳ đã lưu) và bước giữ kỳ đã lưu của `SyncPipeline`.
- **Kiểm.** `tests/test_xskt_source.py` dựng trang giống trang thật (#1600 hai lần, #1601, #1602):
  - Với cursor 1600 hoặc 1601, kỳ mới vẫn được lấy.
  - Với cursor 1599 hoặc không có cursor, nguồn hỏng.
  - Qua `SyncPipeline`, #1602 vào sổ và #1600 đã lưu giữ nguyên.
  - Đột biến:
    - luôn loại cả trang: đỏ;
    - không bao giờ loại: đỏ;
    - đổi `>` thành `>=`: đỏ;
    - bỏ dòng `rejected`: đỏ;
    - `fetch` không truyền cursor: đỏ.
  - Bỏ kỳ mâu thuẫn khỏi danh sách trả về là đột biến tương đương, vì `fetch` đã lọc kỳ ≤ cursor, nên dòng ấy không được giữ.

