# Gộp trang thống kê trùng — 10-12-2026

## Vì sao

Chủ dự án yêu cầu rà các trang và hạng mục thống kê, gộp những bảng hay trang trùng nhau để site bớt dàn trải và dễ
theo dõi. Rà 50 trang trong `docs/` theo nội dung thật (bảng nào, đọc dữ liệu gì, phép tính nào) cho năm chỗ trùng rõ:

| Trang | Trùng với | Bằng chứng |
|---|---|---|
| `landing.html` | `index.html` | Hai tệp trùng từng byte; `build_landing_page` ghi cả hai. |
| `bang-dac-biet-thang.html`, `bang-dac-biet-nam.html` | `bang-dac-biet.html` | Cùng giải Đặc Biệt đủ 5 chữ số, cùng chú giải ô, cùng bộ bật/tắt trường; chỉ khác trục bảng. Ba trang nhúng ba bản lịch sử (~1 MB mỗi bản). |
| `cau-dac-biet-theo-bo-so.html` | `chu-ky-dac-biet.html` | Cùng `specialGaps`: số kỳ chưa về, chu kỳ dài nhất, tổng lần về, xếp theo kỳ chưa về. Trang bộ số thêm cột ngày về gần nhất, trang chu kỳ thêm cột hạng. |
| `thong-ke-tong-hop.html` | `tan-suat-loto.html`, `dau-duoi-loto.html`, `chu-ky-dac-biet.html` | Ma trận tổng nháy và bảng xếp hạng chép Tần suất LOTO; phân bố đầu/đuôi chép Đầu đuôi; cột gan và chu kỳ Đặc Biệt chép Chu kỳ. Phần riêng duy nhất là phân bố theo tổng. |

## Thay đổi

- `bang-dac-biet.html` là một trang có ba nút cách xem: «Theo tuần» (mặc định), «Theo tháng», «Theo năm»
  (`build_stat_pages.CALENDAR_VIEWS`).
  - Mỗi cách xem chỉ hiện điều khiển của nó: tuần có dải ngày và nút dải nhanh, tháng có ô chọn năm, năm có ô chọn tháng.
  - Cách xem đọc và ghi tham số `?xem=tuan|thang|nam` (`bindCalendarViews`), nên liên kết giữ đúng cách xem.
  - Dấu ô ở cách xem tháng và năm khoá theo NGÀY quay (`specialDayKey`), nên một ngày đã đánh dấu ở cách xem tháng
    vẫn được đánh dấu ở cách xem năm.
- `chu-ky-dac-biet.html` thêm cột «Về gần nhất» (ngày, hoặc «chưa về trong dải») của trang bộ số. Ghi chú mốc ngẫu
  nhiên của trang bộ số gộp vào ghi chú của trang chu kỳ.
- `dau-duoi-loto.html` thêm bảng «Theo Tổng» ((Đầu + Đuôi) mod 10) cạnh hai bảng Đầu và Đuôi, cùng thang màu. Đây là
  phần riêng duy nhất của trang Tổng hợp.
- Bỏ `thong-ke-tong-hop.html`, mục menu và tab «Tổng hợp» của nó, cùng CSS và mục bằng chứng chỉ trang ấy dùng.
- Bỏ `landing.html`. `build_landing_page` chỉ ghi `index.html` và `landing_desktop.html` (đợt 2 bỏ nốt trang sau).
- Menu «Thống kê Đặc Biệt» còn một nhóm «Bảng, tần suất & chu kỳ» với bốn trang.

## Địa chỉ cũ

GitHub Pages trả `docs/404.html` cho mọi đường dẫn không có tệp. `src/pages/build_not_found_page.py` dựng trang ấy
với bảng `RETIRED_PAGES`. Một đoạn script trong `<head>` chuyển ngay địa chỉ cũ sang trang mới, giữ phần neo `#…`:

| Địa chỉ cũ | Chuyển tới |
|---|---|
| `landing.html` | `index.html` |
| `bang-dac-biet-thang.html` | `bang-dac-biet.html?xem=thang` |
| `bang-dac-biet-nam.html` | `bang-dac-biet.html?xem=nam` |
| `cau-dac-biet-theo-bo-so.html` | `chu-ky-dac-biet.html` |
| `thong-ke-tong-hop.html` | `tan-suat-loto.html` |

Địa chỉ không có trong bảng ở lại trang «Không tìm thấy trang», kể cả tên thuộc tính của Object (`__proto__`,
`toString`). Pipeline dựng trang 404 ngay sau `build_stat_pages`.

Bảng chuyển nằm NGAY TRONG đoạn script (một đối tượng JS viết lúc dựng trang), không đọc từ khối JSON trên trang. Bản đầu
của PR đọc nó bằng `getElementById(...).textContent` rồi đưa vào `location.replace`, và CodeQL báo lỗi mức cao «DOM text
reinterpreted as HTML»: chữ lấy từ DOM được dùng làm địa chỉ chuyển trang.
`test_the_redirect_never_reads_its_targets_from_the_page` canh luật này. Phép kiểm frontend chạy đoạn script trong ngữ cảnh
không có `document`, nên script đọc lại DOM thì phép kiểm ấy hỏng.

## Phần không chuyển được

Trang Tổng hợp gắn bằng chứng theo dải đang chọn cho ô tổng nháy (nguồn ghi «3 kỳ · 01-09 → 03-09»). Ô cùng loại trên
Tần suất LOTO mở bằng chứng chung của trang: con số vẫn theo dải, phần nguồn mô tả cả sổ. Phép kiểm cũ được chuyển sang
Tần suất LOTO và chỉ ghim con số. Muốn nguồn theo dải trên Tần suất LOTO thì làm riêng.

## Dung lượng

Năm tệp bỏ khỏi `docs/` nặng 5,47 MB (mỗi trang nhúng lịch sử ~1 MB và được ghi lại mỗi lượt pipeline). Trang 404 mới
nặng 175 KB.

## Kiểm thử

- `PYTHONPATH=src python -m pytest tests/web tests/site tests/pages`: 1 677 passed, 25 skipped trước khi thêm phép kiểm
  mới; `tests/repo tests/pipeline`: 468 passed.
- `npm test --prefix tests/frontend`: xanh, thêm `not-found.test.mjs` và năm phép kiểm cách xem trong
  `special-marking.test.mjs`.
- Phép kiểm mới, mỗi phép đã thử đột biến và đỏ:
  - đọc `?xem`, ghi `?xem`, ẩn điều khiển của cách xem khác, câu giải thích, điều phối sang đúng hàm dựng, khoá dấu theo
    ngày (`special-marking.test.mjs`, `test_stat_pages.py`);
  - bảng chuyển địa chỉ trỏ trang có thật, trang cũ đã gỡ, pipeline dựng trang 404 (`tests/pages/test_not_found_page.py`);
  - luật CSS tô màu phủ mọi bảng mà `renderHeadTail` tô, gồm `#sp-sum` (`test_loto_stat_readability.py`). Lần soi đầu
    trên Chromium thấy bảng Tổng không có màu vì luật CSS chỉ khai `#sp-head,#sp-tail`; JSDOM không thấy lỗi này.
- `scripts/browser/check_stat_tables_browser.py` trên Chromium: 214 trạng thái xanh, gồm ba cách xem của Bảng Đặc Biệt ở
  390 và 1440 px, sáng và tối.
- Máy chủ giả lập Pages (đường dẫn `/VLA/`, trả `404.html` cho tệp vắng): năm địa chỉ cũ chuyển đúng, neo được giữ,
  địa chỉ lạ ở lại trang 404, không lỗi script.

## Đợt 2 — 11-12-2026

Ba câu hỏi để ngỏ ở đợt 1, chủ dự án trả lời «1. Bỏ hẳn 2. Gộp trong Dashboard 3. Xoá bỏ»:

| Trang | Quyết định | Nội dung đi đâu |
|---|---|---|
| `statistics.html` (3,11 MB) | Bỏ hẳn | Khối thống kê của `index.html` đọc đúng các CSV ấy; bảng Đặc Biệt tĩnh trùng `bang-dac-biet.html`. |
| `ml_top10_loto.html`, `ml_top10_de.html` (0,22 MB mỗi trang) | Gộp vào `dashboard.html` | Nhóm 05 «Thành phần học máy», hai thẻ `#app-dash-ml-loto`, `#app-dash-ml-de`. |
| `landing_desktop.html` (1,27 MB) | Xoá | Trang chủ chỉ còn một bố cục. |

### Thay đổi

- `web.dashboard_tables.ml_prediction_table` và `ml_card` dựng thẻ thành phần ML: bảng xếp hạng giữ thứ tự và độ chính
  xác của trang cũ (`prob_percent` 3 chữ số, `prob` 6 chữ số), tóm tắt «Kỳ dự báo · Mức tin · Danh sách công bố» và câu
  nói phép co `p = trust·thô + (1 − trust)·nền` theo ba trạng thái (chưa có mức tin, mức tin 0, đang dùng). Mỗi hàng giữ
  bằng chứng riêng (`ml_row_evidence`), mục tóm tắt trỏ `#app-dash-ml-<mode> .app-lab-summary`.
- Nhóm rail «Thống kê» chỉ chứa `statistics.html` nên bỏ; rail còn bảy nhóm. Nhóm «Dự báo» trỏ «Thành phần ML» tới
  `dashboard.html#app-dash-ml-loto`. Sổ phỏng đoán (`prediction_board`) ghi nguồn ML bằng địa chỉ mới.
- Trang chủ bỏ nút «Mở giao diện máy tính»; ô tính năng và lối tắt thống kê trỏ `tan-suat-loto.html` và
  `#tan-suat-loto`. Trang Live, Phòng nghiên cứu, Bảng ĐB ngày mai, `DASHBOARD.md`, README đổi liên kết tương tự.
- Gỡ `build_docs_ml.py`, `build_statistics_dashboard.py`, `ml_forecast.css`, hai bước pipeline, các dòng trong kịch bản
  phát hành và `update-data.yml`, `SITE_SEARCH_EXTRAS`, lớp `desktop-view` và mẫu dấu giờ `footerBuilt` (không trang
  nào còn dùng).
- Gỡ `data/stats/advanced/statistics_manifest.json` và hàm ghi nó (`statistical_matrices._manifest`): người đọc duy
  nhất là trình dựng `statistics.html` (`tests/stats/test_advanced_tables_are_read.py`).
- Thẻ ML có cột và cỡ chữ riêng (`.app-dash-ml` trong `dashboard_tables.css`). Lần soi đầu trên Chromium thấy luật chung
  `th:first-child{width:52%}` làm cột «Hạng» chiếm nửa bảng, khối tóm tắt kẹt trong lưới ba cột của trang ML cũ, và ở
  390 px số xác suất xuống dòng giữa số («23.78 / 9%»). Nhãn thẻ đổi «10 số» → «Top 10» vì phông đơn cách không có chữ
  «ố» dựng sẵn, dấu sắc tách khỏi chữ.
- `scripts/browser/check_ui_browser.py` (chạy trong `ci.yml`): rail còn 9 biểu tượng; `404.html` khai trong
  `PAGES_WITHOUT_NUMBERS` vì không có con số nào để mở bằng chứng. Lỗi này có từ đợt 1 (trang 404 mới) nhưng chỉ lộ khi
  chạy script; script kèm phép buộc trang khai như thế quả thật không có số nào nhận bằng chứng.
- `RETIRED_PAGES` thêm bốn địa chỉ. Đích có neo (`dashboard.html#app-dash-ml-de`) thì đoạn chuyển hướng giữ neo của
  đích, không ghép neo cũ vào sau; đích không neo vẫn giữ neo cũ (`statistics.html#gan-nhip` → `index.html#gan-nhip`).
  Phép kiểm buộc neo của đích có thật trong trang đích.

| Địa chỉ cũ | Chuyển tới |
|---|---|
| `statistics.html` | `index.html` |
| `ml_top10_loto.html` | `dashboard.html#app-dash-ml-loto` |
| `ml_top10_de.html` | `dashboard.html#app-dash-ml-de` |
| `landing_desktop.html` | `index.html` |

### Phần không chuyển được

- Bảng «AI nhận định cầu-kèo» 30 hàng có cột lý do và bằng chứng dạng chữ. Trang chủ có top 10 Cầu Kèo kèm điểm, báo cáo
  kiểm định và ma trận điểm AI; lời giải thích từng số mở bằng nhấp. Bằng chứng theo cột cho đầu vào thô của Cầu Kèo
  cũng mất theo bảng.
- Lịch Đặc Biệt theo năm có ô tìm số. `bang-dac-biet.html?xem=thang` có lưới năm, không có ô tìm.
- Bảng có điều kiện sâu hơn (45 hàng; trang chủ 12) và các biểu đồ cột.
- Hai trang ML mất tiêu đề và nút chuyển LOTO/Đặc Biệt riêng; hai thẻ nằm cạnh nhau trong cùng nhóm.

### Dung lượng

Bốn tệp bỏ nặng 4,83 MB. `dashboard.html` tăng 25 KB (273 → 299 KB).

### Kiểm thử đợt 2

- `PYTHONPATH=src python -m pytest tests -q`: 4 412 passed, 26 skipped. Ba bộ kiểm trình duyệt tự bỏ qua khi thiếu Chromium,
  chạy riêng với Chromium thật: `test_phone_controls_browser.py` 12 passed, `test_evidence_browser.py` và
  `test_pair_marking_browser.py` 16 passed.
- `npm test --prefix tests/frontend`: 317/317.
- Bốn kịch bản chốt phát hành (`release_check.sh`, `research_release_check.sh`, `domain_challenger_check.sh`,
  `number_integrity_check.sh`) xanh, chạy trên worktree riêng của commit vì chúng huấn luyện lại và ghi dữ liệu.
- `scripts/browser/check_ui_browser.py`: 168 trạng thái (42 trang × 390/1440 px × sáng/tối), 0 lỗi.
  `check_stat_tables_browser.py`: 214 trạng thái xanh.
- Máy chủ giả lập Pages: bốn địa chỉ cũ chuyển đúng, kể cả `statistics.html#gan-nhip` → `index.html#gan-nhip` và
  `ml_top10_de.html#app-lab-ranking` → `dashboard.html#app-dash-ml-de`; không lỗi script.
- 15 đột biến, mỗi đột biến làm phép kiểm tương ứng đỏ: chuyển hướng ghép neo cũ vào đích có neo; đích trỏ neo không có;
  thẻ ML đổi neo; mục tóm tắt trỏ mọi thẻ; bằng chứng hàng sai cột; mức tin 0 đọc như chưa có; bảng ML mất luật cột
  «Hạng»; số xác suất xuống dòng; ô nhiệt chữ trắng trên nền sáng; ô nhiệt trao màu cho thẻ con; trang chủ có lại lớp
  `desktop-view`; hàng ML trên Dashboard mất bằng chứng; menu còn trỏ `statistics.html`; nguồn bằng chứng trỏ neo hoặc
  trang không có.
- Phép kiểm ô nhiệt (đọc chữ đạt AA, không trao màu cho thẻ con) chuyển từ `statistics.html` sang 1 100 ô nhiệt của
  trang chủ. Phép kiểm nguồn bằng chứng nay nhận địa chỉ có neo và buộc neo có thật trong trang đích.

## Còn để ngỏ

- Trang chủ có nên giữ các khối thống kê hay chỉ giữ kết quả, dự báo và liên kết sang trang thống kê.
