# Kế hoạch giữ dung lượng kho trong ngưỡng an toàn (05-11-2026, đo lại 06-11-2026)

**Trạng thái:**
- Phương án 1 (theo dõi hằng tuần) đã làm ngày 06-11-2026, theo duyệt của chủ dự án.
- Phương án 3 (hai bảng nghiên cứu lớn) đã làm ngày 07-11-2026, theo duyệt của chủ dự án.
- Phương án 2 (xlsx) đã làm ngày 09-11-2026, theo duyệt của chủ dự án.
- Phương án 3 mở rộng (năm bảng chẩn đoán nữa) đã làm ngày 11-11-2026, theo duyệt của chủ dự án.
- Phương án 4 và 5 CHỜ CHỦ DỰ ÁN DUYỆT.

**Mục tiêu:** giữ gói git của kho dưới 1 GB. GitHub khuyên giữ kho dưới 1 GB, và rất nên dưới 5 GB.

Mọi bản clone đầy đủ đều tải toàn bộ lịch sử. Trên Actions, ba job làm việc ấy mỗi lượt:
- `canonical` và `update` của `update-data.yml`;
- `dashboard-refresh.yml`.

Mọi job khác chỉ lấy commit cuối (`fetch-depth` mặc định là 1). Bản đầu của tài liệu này viết «mỗi runner
đều tải toàn bộ lịch sử»: sai.

## Số đo

Đo ngày 06-11-2026 bằng `scripts/ops/repo_growth.py`, trên bản clone đầy đủ của `main`: 2 890 commit,
tới `791f40baf` lúc 21:26 giờ VN. Lệnh đo nằm ở cuối tài liệu.

| Số đo | Giá trị |
|---|---|
| Gói git | 608 MB (580 MiB) |
| Tăng 7 ngày (30-10 → 06-11), tính theo gói mỏng (đúng lượng git phải lưu thêm) | 50,1 MB |
| Tăng mỗi ngày từ 25-10 tới 04-11 (trước và trong ngày dọn) | 7–10 MB (riêng 24-10: 16 MB) |
| Tăng ngày 05-11, ngày đủ đầu tiên sau đợt dọn | 4,4 MB |
| Tăng ngày 06-11 (có PR #212 và một lượt chạy lại) | 5,5 MB |
| Dự báo | ở 4,4 MB/ngày, chạm 1 GB sau ≈ 89 ngày (≈ 3 tháng); ở tốc độ tuần qua (7,2 MB/ngày), sau ≈ 55 ngày |

Đợt dọn ngày 04-11 là PR #206: gỡ 64 MB bảng JSON bản sao và 19 ảnh không dùng.

### Đính chính số đo ngày 05-11

Bản đầu của tài liệu này đo trên bản clone NÔNG của phiên làm việc, nên ba số sai:

- **«Gói 642 MB»** là gói của bản nông (642 MiB, dồn qua nhiều lần fetch). Bản đầy đủ là 580 MiB, tức
  608 MB.
- **«41 MB trong 7 ngày»**: chuỗi cha thứ nhất của bản nông chỉ còn tới 01-11. Vì thế mốc «7 ngày trước» rơi
  vào một commit nhánh phụ ngày 24-10.
- **«≈ 3 MB/ngày sau đợt dọn»** đo trên 1,2 ngày, trước lượt chạy lại và PR #212. Ngày đủ đầu tiên sau đợt
  dọn là 4,4 MB.

Số «74 MB/tuần» của bản rà soát trước đó cũng sai, vì nó cộng `%(objectsize:disk)` của từng blob. Phép cộng
ấy bỏ qua delta. Nó còn nặng thêm vì gói của máy chủ giữ bản MỚI nhất nguyên vẹn và lưu bản cũ thành delta.

Kịch bản đo nay từ chối bản nông (thoát 2) và chọn mốc theo chuỗi cha thứ nhất. Hai luật này được ghim trong
`tests/repo/test_repo_growth.py`.

## Nguồn tăng

Bảng chia CHÍNH gói mỏng. Chỉ mục của gói cho biết mỗi đối tượng chiếm bao nhiêu byte, đã tính delta, nên
các dòng cộng lại đúng bằng phần tăng. «Sau dọn» là 1,9 ngày, từ 05-11 0:00 tới 06-11 21:26 giờ VN, tổng
10,2 MB.

| Nhóm | 7 ngày (30-10 → 06-11) | Sau dọn |
|---|---|---|
| `data/stats` | 12,7 MB (25%) | 2,8 MB (27%) |
| `data/research` | 9,1 MB (18%) | 2,8 MB (28%) |
| `images` | 8,4 MB (17%) | 0,4 MB (4%) |
| `docs` | 7,6 MB (15%) | 1,4 MB (14%) |
| `data/excel` | 4,2 MB (8%) | 1,4 MB (14%) |
| `data/evaluation` | 2,4 MB (5%) | 0,1 MB (1%) |
| `data/soi_cau` | 1,6 MB (3%) | 0,4 MB (4%) |

Tệp lớn nhất sau dọn:

| Tệp | MB | Tỉ phần |
|---|---|---|
| `data/research/crosslag_positional/crosslag_rules.csv` | 1,5 | 15% |
| `data/stats/conditional/loto_nextday_given_special_long.csv` | 0,9 | 9% |
| `data/excel/xsmb.xlsx` | 0,7 | 7% |
| `data/excel/xsmb-2-digits.xlsx` | 0,5 | 5% |
| `data/research/legacy_extensions/pair_recency_loto.csv` | 0,4 | 4% |
| `data/soi_cau/path_ui/paths_loto_stable.csv` | 0,3 | 3% |

Bản đầu của tài liệu xếp `docs/` đầu bảng (≈ 10 MB/ngày, «khoảng 2/3 phần tăng»). Số ấy cũng cộng blob nén
từng cái. Theo gói mỏng, `docs/` chỉ chiếm khoảng 15%.

## Đã làm

### PR #212

- Lượt pipeline chạy lại trên cùng dữ liệu không còn ghi lại tệp chỉ đổi giờ. Lượt 19:33 ngày 05-11 từng
  ghi lại 125 tệp. Phần này chủ yếu bớt commit rác; dung lượng tiết kiệm không lớn, vì git lưu delta rất
  tốt cho các bản gần giống nhau.
- Sắp xếp ổn định toàn `src`, nên hàng hoà điểm không còn đảo qua lại giữa các lượt chạy.

### Phương án 1 (06-11-2026)

- **Workflow:** `.github/workflows/repo-growth.yml` (từ 31-12-2026 là job `measure` của `weekly-checks.yml`), chạy
  thứ Hai và chạy tay được. Nó lấy bản clone đầy đủ rồi gọi `scripts/ops/repo_growth.py --days 7 --limit-mb 40`.
- **Trang tóm tắt** của lượt chạy có: gói, phần tăng 7 ngày, số ngày tới 1 GB, và phần tăng theo thư mục.
- **Đỏ** khi kho tăng quá 40 MB/tuần.
- **Lượt đầu (thứ Hai 09-11) nhiều khả năng đỏ.** Cửa sổ bắt đầu 10:41 ngày 02-11, nên còn chứa phần lớn ba
  ngày 02–04-11, trước và trong ngày dọn (tối đa ≈ 26 MB). Lượt 16-11 là tuần đầu tiên nằm trọn sau đợt dọn
  và PR #212.

### Phương án 3 (07-11-2026): hai bảng nghiên cứu lớn, lợi ước tính ≈ 24% (≈ 1,3 MB/ngày)

Hai bảng chỉ có trang Phòng nghiên cứu đọc, và trang chỉ hiện 10 dòng của mỗi bảng. Ngoài trang, chỉ
`research_release_check.sh` đọc chúng; kịch bản ấy tự chạy hai phòng thí nghiệm trước khi kiểm.

| Bảng đầy đủ (ra khỏi git) | Bản cắt (git theo dõi, trang đọc) |
|---|---|
| `crosslag_rules.csv`, 5 832 quy tắc, 3,2 MB | `crosslag_rules_top.csv`, 199 dòng, 107 KB (`crosslag_positional_lab.cut_table`) |
| `loto_nextday_given_special_long.csv`, 10 000 ô, 1,8 MB | `current_special_next_loto.csv`, 20 dòng, 4 KB (`conditional_nextday.current_special_rows`) |

- **Bản cắt của bảng vị trí chéo** giữ ba loại dòng: mọi quy tắc qua cổng nghiên cứu, 100 dòng đầu theo thứ tự
  của trang, và 100 quy tắc có p huấn luyện nhỏ nhất.
- **Bản cắt của bảng có điều kiện** là 20 con LOTO của trạng thái Đặc Biệt hiện tại. Tệp này đã có sẵn từ
  trước; trang chuyển sang đọc nó.
- **Bảng đầy đủ** vẫn được sinh mỗi lượt. Nó nằm trong `.gitignore`, và `update-data.yml` tải nó lên artifact
  `research-full-tables-*`, giữ 30 ngày.
- **Kiểm chứng:**
  - trang dựng từ hai bản cắt trùng từng byte với trang đã xuất bản;
  - chạy lại hai phòng thí nghiệm trên dữ liệu thật ra tệp trùng từng byte với tệp pipeline đã ghi;
  - `tests/research/test_research_table_cuts.py` buộc trang dựng chỉ từ tệp git theo dõi phải trùng trang
    dựng từ bảng đầy đủ.
- **Đo lại** ở lượt theo dõi thứ Hai 16-11. Ước tính tốc độ giảm từ ≈ 4,4 xuống ≈ 3,4 MB/ngày, và kho chạm
  1 GB sau ≈ 115 ngày thay vì ≈ 89.

### Phương án 2 (09-11-2026): xlsx ra khỏi git, lợi ước tính ≈ 13% (≈ 0,7 MB/ngày)

xlsx là zip đã nén, nên git gần như không lấy được delta giữa hai phiên bản. Bốn tệp trong `data/excel/`
(`xsmb.xlsx`, `xsmb-2-digits.xlsx`, `xsmb-sparse.xlsx`, `statistics_matrices.xlsx`, cộng ≈ 2,5 MB) nay nằm trong
`.gitignore`. Dữ liệu không mất: `validate_excel_integrity` buộc xlsx trùng từng ô với `data/xsmb*.csv`, mà CSV vẫn
nằm trong git.

Kiểm ai đọc xlsx từ git:
- **`validate_excel_integrity`** (bước pipeline không được hỏng): mọi lượt đã dựng lại xlsx trước bước này.
  `sync.py` gọi `Lottery.dump()` cả khi không có kỳ mới. Bản xlsx theo ngày vốn đã không nằm trong git mà bước
  này vẫn đòi nó.
- **`number_integrity_check.sh`**: tự dựng lại xlsx bằng `Lottery.dump()` trước khi đối chiếu.
- **Liên kết tải trên trang: không có.** Không trang nào trỏ tới `data/excel/*.xlsx`. Trang Sổ kết quả tự dựng
  xlsx ngay trong trình duyệt.

**Khác bản kế hoạch: xlsx lên artifact của workflow, không lên Pages.** Bản kế hoạch định dựng xlsx trong
artifact Pages «để vẫn tải được từ trang». Hai lý do đổi:
- Trang hiện không có liên kết tải nào, nên không có gì phải giữ.
- Có năm chỗ triển khai Pages, mỗi chỗ tải nguyên `docs/` lên: `pages.yml`, hai job của `update-data.yml`,
  `vietlott-results.yml`, `regional-results.yml`. Chỗ nào không tự dựng xlsx thì lượt triển khai của nó xoá xlsx
  khỏi trang. Hai trong năm chỗ còn không cài thư viện Python nào.

Nay lượt «Hoàn tất XSMB, thống kê và AI/ML» tải xlsx lên artifact `excel-<run>-<attempt>`, giữ 30 ngày.
README ghi rõ điều đó. Nếu cần tải công khai từ trang, đó là một việc riêng: dựng xlsx ở cả năm chỗ triển khai.

Phép kiểm: `tests/repo/test_excel_outputs_out_of_git.py` buộc ba điều:
- mọi xlsx bước xuất sinh ra đều nằm ngoài git;
- workflow lưu chúng lên artifact;
- pipeline dựng lại chúng trước bước đối chiếu.

## Đo lại ngày 10-11-2026: ước tính của hai phương án lệch

Đo trên bản clone đầy đủ tới `018e76f9a` (10-11 07:23 giờ VN), theo NGÀY TRỌN (17:00 UTC → 17:00 UTC), gói mỏng:

| Ngày | Tổng | `data/excel` | `data/stats` | `docs` | `data/research` |
|---|---|---|---|---|---|
| 06-11, trước phương án 3 | 5,7 MB | 1,2 | 1,6 | 0,8 | 1,1 |
| 08-11, sau phương án 3 | 5,2 MB | 1,5 | 1,1 | 1,0 | 0,8 |
| 09-11, sau phương án 3 | 5,1 MB | 1,6 | 1,1 | 0,9 | 0,8 |

Các ước tính ở trên dựa vào một cửa sổ 1,9 ngày, quá ngắn, nên lệch:

- **Mức nền** trước hai phương án là ≈ 5,7 MB/ngày, không phải 4,4. Ngày 05-11 thấp hơn các ngày khác.
- **Phương án 3** bớt ≈ 0,8 MB/ngày (`data/stats` −0,5; `data/research` −0,3), không phải 1,3.
- **xlsx** tăng ≈ 1,5 MB/ngày, tức ≈ 30% chứ không phải 13%. Mỗi kỳ ghi một bản mới của cả ba tệp sổ chuẩn, và git
  lưu nguyên từng bản. Phương án 2 vì thế là khoản lớn nhất.
- **Sau cả hai phương án**, ước tính còn ≈ 3,6 MB/ngày: kho chạm 1 GB sau ≈ 100 ngày, không phải ≈ 140.

Kích thước bản clone dao động theo lần đóng gói của máy chủ: 608 MB (06-11), 631 MB (09-11), 633 MB (10-11), trong
khi gói mỏng của quãng ấy chỉ ≈ 17 MB. Đọc xu hướng qua nhiều tuần ở lượt theo dõi, đừng đọc một điểm.

Nguồn lớn nhất còn lại ngoài xlsx, theo tệp, trong 2,95 ngày từ 07-11 08:30 tới 10-11 07:23 giờ VN:

| Tệp | MB |
|---|---|
| `data/research/legacy_extensions/pair_recency_loto.csv` | 0,7 |
| `data/stats/advanced/period_frequency_de_week.csv` | 0,4 |
| `data/research/research_firewall_loto.csv` | 0,4 |
| `data/research/research_firewall_de.csv` | 0,4 |
| `data/research/path_timelines/path_timeline_loto.csv` | 0,4 |
| `docs/statistics.html` | 0,4 |
| `images/heatmap.jpg` | 0,3 |

Bốn bảng `data/research` ở trên cộng lại ≈ 0,6 MB/ngày. Chúng đã ra khỏi git ngày 11-11-2026; xem mục kế tiếp.

## Phương án 3 mở rộng (11-11-2026): năm bảng chẩn đoán nữa, lợi ước tính ≈ 0,6 MB/ngày

Năm bảng: bốn bảng ở trên và `path_timeline_de.csv` (0,1 MB trong cùng 2,95 ngày), do cùng một trình ghi với
bảng LOTO. Cộng lại ≈ 2,0 MB trong 2,95 ngày, tức ≈ 0,7 MB/ngày.

**Ai đọc chúng:** không trang nào và không bước pipeline nào. Trang Phòng nghiên cứu chỉ đọc
`research_firewall_report.json`. Ngoài trình ghi, chỉ `research_release_check.sh` đọc năm bảng, sau khi tự chạy
lại các trình ghi. `data/stats/descriptive_ext/pair_recency_loto.csv` là một bảng KHÁC (300 cặp, trang cặp đọc),
không đổi.

| Bảng đầy đủ (ra khỏi git) | Bản cắt (git theo dõi) |
|---|---|
| `research_firewall_loto.csv`, 1 458 giả thuyết, 487 KB | `research_firewall_loto_top.csv`, 189 dòng, 63 KB |
| `research_firewall_de.csv`, 1 458 giả thuyết, 497 KB | `research_firewall_de_top.csv`, 191 dòng, 65 KB |
| `path_timelines/path_timeline_loto.csv`, 800 đường cầu, 1 956 KB | `path_timeline_loto_top.csv`, 50 dòng, 122 KB |
| `path_timelines/path_timeline_de.csv`, 318 đường cầu, 778 KB | `path_timeline_de_top.csv`, 50 dòng, 123 KB |
| `legacy_extensions/pair_recency_loto.csv`, 4 950 cặp, 1 080 KB | `pair_recency_loto_top.csv`, 300 dòng, 65 KB |

- **Bản cắt của bảng tường lửa** (`research_firewall.cut_table`) giữ mọi giả thuyết đủ điều kiện vận hành, 100 dòng
  đầu bảng và 100 giả thuyết có p huấn luyện nhỏ nhất. Hai bản cắt còn lại là phần đầu của bảng, theo đúng thứ tự
  trình ghi đã xếp: 50 đường cầu điểm cao nhất, 300 cặp có độ nâng đồng xuất hiện cao nhất.
- **Một phép cắt chung:** `core.table_cuts.cut_ranked`. Bản cắt của bảng vị trí chéo (đợt 07-11) cũng gọi nó;
  trên bảng thật nó cho đúng 199 dòng như trước.
- **Một danh sách:** `core.table_cuts.FULL_TABLE_CUTS` khai cả bảy cặp bảng đầy đủ → bản cắt.
  `tests/research/test_research_table_cuts.py` buộc ba nơi khớp với nó: `.gitignore` (cả hai chiều), bước lưu
  artifact `research-full-tables-*` của `update-data.yml`, và tệp mà từng trình ghi thật sự ghi.
- **Kiểm chứng:** chạy ba trình ghi đã sửa trên dữ liệu thật ngày 10-11: cả năm bảng đầy đủ trùng từng byte với
  tệp pipeline đã ghi; manifest và báo cáo chỉ thêm trường số dòng của bản cắt. `research_release_check.sh` so từng
  bản cắt với bảng đầy đủ nó vừa sinh.
- **Ước tính, chưa đo:** năm bản cắt cộng 439 KB, bằng ≈ 9% của năm bảng đầy đủ (4,8 MB). Nếu bản cắt đổi mỗi kỳ
  theo cùng tỉ lệ, phần tăng giảm ≈ 0,6 MB/ngày: từ ≈ 3,6 xuống ≈ 3,0 MB/ngày, và kho chạm 1 GB sau ≈ 130 ngày.
  Số thật đọc ở lượt theo dõi hằng tuần.

## Đo lại ngày 15-11-2026: phép đo dùng lại delta của máy chủ

Phép đo hằng tuần từng dùng lại cặp delta có sẵn trong gói của bản clone, tức cặp máy chủ đã chọn. Tuần 08 → 15-11,
năm trong bảy phiên bản `docs/ket-qua-mien-trung.html` là delta với trang Miền Nam (134 KB mỗi bản, nén) thay vì
với bản hôm trước của chính nó (1,7 KB). Đổi `--window` (10, 50 hay 250) không đổi gì, vì delta dùng lại không qua
bước tìm. Thêm `--no-reuse-delta` thì delta được tìm lại từ đầu:

| Cách đo | Gói mỏng 7 ngày | Trang Miền Trung |
|---|---|---|
| Dùng lại delta của gói clone (trước 15-11) | 24,5 MB | 0,7 MB |
| Tìm lại delta (`--no-reuse-delta`, từ 15-11) | 18,5 MB (≈ 2,6 MB/ngày) | 0,0 MB |

Số mới đo phần tăng do chính các commit gây ra. Máy chủ lưu bao nhiêu còn tuỳ cách nó gói lại, và ta không đo được
điều ấy từ bản clone. `tests/repo/test_repo_growth.py` dựng đúng hình dạng ấy: một gói có delta chéo giữa hai trang.

## Các phương án còn lại (chưa làm)

Xếp theo tỉ lệ lợi ích trên rủi ro. Phần lợi là tỉ phần của phần tăng sau dọn ở bảng trên.

### 4. Thôi theo dõi trang dựng sẵn trong `docs/`: lớn, lợi ≈ 15% (≈ 0,8 MB/ngày)

Trang được dựng trong CI và triển khai thẳng từ artifact: `pages.yml` đã tải `docs/` lên bằng
`upload-pages-artifact`. Bỏ theo dõi `docs/` thì phải giải quyết bốn việc:

- `docs/live.html` là trang viết tay, phải tiếp tục được theo dõi; `refresh_live_page` bọc lại khung cho nó.
- Bộ kiểm `tests/site` và job `verify-published-pages` đọc `docs/` từ kho. Chúng phải chạy trên bản vừa
  dựng trong CI.
- `vietlott-results.yml` dựng tám trang Vietlott từ cache engine, không gọi mạng, rồi commit. Cần một chỗ
  ghép hai nguồn trang trước khi triển khai, giữ luật «`pages.yml` là workflow triển khai duy nhất».
- Bộ kiểm PR khi ấy không còn thấy trang đã xuất bản. Cần dựng trang trong CI của PR, thêm vài phút.

Rủi ro cao mà lợi chỉ ≈ 15%, nên phương án này không còn là đòn bẩy chính như bản đầu viết.

### 5. Viết lại lịch sử để gỡ blob cũ: chỉ khi thật cần

Dùng `git filter-repo` gỡ các phiên bản cũ của `docs/` và `data/` khỏi lịch sử. Gói giảm mạnh ngay, nhưng
phải đẩy đè `main`: mọi bản clone, nhánh và PR đang mở đều phải dựng lại. Chỉ nên làm một lần, sau các
phương án 2–4, và khi chủ dự án đồng ý rõ ràng.

## Đề xuất

1. Đọc lượt theo dõi thứ Hai 16-11, tuần đầu nằm trọn sau đợt dọn và sau phương án 2 và 3. Theo số đo lại
   ngày 10-11, ước tính tốc độ giảm từ ≈ 5,7 xuống ≈ 3,6 MB/ngày, và kho chạm 1 GB sau ≈ 100 ngày. Năm bảng
   chẩn đoán ra khỏi git ngày 11-11 nên tuần ấy chỉ mang 5 ngày của thay đổi này; ước tính sau nó là ≈ 3,0 MB/ngày.
2. Phương án 4 chỉ làm khi 2 và 3 chưa đủ. Viết thiết kế riêng trước (`documentation/architecture/`).
3. Phương án 5 không làm, trừ khi chủ dự án yêu cầu.

## Lệnh đo

Chạy trên bản clone ĐẦY ĐỦ. Bản nông bị từ chối, vì nó cho số sai mà trông hợp lý.

```bash
git clone --bare --single-branch --branch main https://github.com/beuvivu/VLA vla.git

# Phần tăng 7 ngày gần nhất, chia theo thư mục.
python3 scripts/ops/repo_growth.py --repo vla.git --ref main --days 7 --summary /dev/null

# Đúng các số của tài liệu này: ghim commit đỉnh 06-11 21:26 giờ VN.
python3 scripts/ops/repo_growth.py --repo vla.git --ref 791f40baf --now 2026-11-06T14:26:32+00:00 \
  --days 7 --summary /dev/null
python3 scripts/ops/repo_growth.py --repo vla.git --ref 791f40baf --now 2026-11-06T14:26:32+00:00 \
  --days 1.8934 --by-file --top 15 --summary /dev/null
```
