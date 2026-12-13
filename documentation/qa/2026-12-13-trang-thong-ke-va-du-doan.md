# Hai trang chuyên biệt: Tổng quan thống kê và Dự đoán kỳ tới — 13-12-2026

## Yêu cầu

Chủ dự án yêu cầu: «Với thiết kế giao diện hiện tại, tạo 2 trang chuyên biệt có hiển thị trên menu: một trang tập trung
toàn bộ các phần về thống kê được sắp xếp khoa học và có logic dễ quan sát theo dõi và nắm bắt; một trang chỉ tập trung
về dự đoán, phán đoán, cầu kèo v.v... tập trung tất cả hướng về hôm sau, sắp xếp theo thứ tự Đặc biệt trước, Loto sau,
một cách tinh tế, khoa học, và có logic».

## Hai trang

| Trang | Trình dựng | Đọc | Bước pipeline |
|---|---|---|---|
| `docs/thong-ke.html` «Tổng quan thống kê» | `src/pages/build_stats_overview.py` | `data/xsmb.csv`, `data/stats/significance/*`, `data/stats/hazard/hazard_loto.csv`, `data/stats/conditional/manifest.json`, `data/stats/weekday/weekday_loto_summary.json`, `data/stats/venue/xsmb_venue_effects.json` | ngay sau `build_stat_pages` |
| `docs/du-doan-ky-toi.html` «Dự đoán kỳ tới» | `src/pages/build_next_draw_page.py` | `data/evaluation/prediction_board/<kỳ>.json`, `data/evaluation/board_record/record.json`, cùng hai bảng tham khảo theo thứ và «hôm trước → hôm sau» | ngay sau `board_record` |

Cả hai dùng chung `src/web/hub_ui.py` (định dạng số kiểu Việt, khung hero, mục lục neo, khối mục, biểu đồ đường cộng dồn)
và `src/web/templates/hub_pages.css` (lớp `app-hub-*`, chèn nội tuyến; màu đọc token, Đặc Biệt dùng cặp token đỏ, LOTO dùng
cặp token nhấn). Không có JavaScript riêng: mọi con số in sẵn khi dựng, bằng chứng từng ô đi qua
`evidence_catalog.values_block`.

### Tổng quan thống kê

Thứ tự đọc: kết luận từ số đo → bốn chỉ số (kỳ trong sổ, Đặc Biệt gần nhất, Đặc Biệt gan nhất, lô gan nhất) → 01 Đặc Biệt
(10 kỳ gần nhất, tần suất ba cửa sổ, đầu · đuôi · tổng, chu kỳ) → 02 LOTO (bản đồ 00–99 theo z, tần suất ba cửa sổ, đầu ·
đuôi, lô gan, cặp lộn) → 03 Quan hệ giữa các kỳ (khả năng về theo số ngày vắng kèm khoảng tin cậy 95%, «hôm trước → hôm
sau», theo thứ, đài quay) → 04 Kiểm định ngẫu nhiên. Mỗi khối có liên kết tới trang đầy đủ; trang dẫn tới đủ chín trang của
nhóm menu «Thống kê» (`PAGES_LINKED`, phép kiểm buộc khớp menu).

- Câu kết luận in từ `global_diagnostics.json` và số ô có q < 0,05 trong sáu bảng tần suất; có ô dưới ngưỡng thì giọng câu
  đổi (`data-tone="signal"`).
- Gan dùng đúng định nghĩa của `stat_pages.js`: Đặc Biệt so chu kỳ (`t − lần trước`), LOTO so số kỳ trượt giữa hai lần về
  (`t − lần trước − 1`). Cờ «vượt kỷ lục cũ» theo đơn vị của từng kỷ lục: Đặc Biệt khi số kỳ chưa về ≥ chu kỳ dài nhất (chu
  kỳ tính cả kỳ về), LOTO khi lớn hơn gan cực đại.
- Đầu · đuôi · tổng là phép χ² 9 bậc tự do so với phân bố đều; cặp lộn so với `1 − 2·0,99²⁷ + 0,98²⁷` mỗi kỳ (phép kiểm đối
  chiếu với phép đếm từng giải).

### Dự đoán kỳ tới

Thứ tự đọc: kỳ quay, giờ ghi sổ và giờ khoá (đọc từ sổ) → kết luận cả họ từ `record.json` → 01 Đặc Biệt → 02 LOTO →
03 Bảng mô phỏng → Cách đọc. Trong mỗi phần: bản đồ đồng thuận 10 × 10 (số danh sách nêu đích danh từng số, mục rộng hơn hai
số — bộ số, chạm — không vào bản đồ), rồi mô hình xác suất, (LOTO) nhiều nháy và xiên, soi cầu, và thống kê tham khảo theo
lịch sử. Mỗi danh sách in luật trúng của chính nó, xác suất chọn bừa của đúng sự kiện ấy, các mục, và thành tích qua các kỳ đã
quay (đường mục trúng trừ kỳ vọng cộng dồn trong dải 95% phủ suốt, p và p sau Holm).

- Mỗi danh sách của `prediction_board.SOURCES` có đúng một chỗ, và chỗ ấy khớp loại của nó (`kind`): Đặc Biệt vào phần
  Đặc Biệt, LOTO/hai nháy/xiên vào phần LOTO, bảng mô phỏng riêng. Danh sách mới chưa xếp chỗ vẫn hiện, trong «Danh sách khác».
- Danh sách vắng kỳ này (sổ ghi `missing`) hoặc vắng hẳn nhưng đã có thành tích vẫn có thẻ, ghi lý do.
- Sổ chỉ hiện khi kỳ đích sau kỳ đã lưu cuối cùng; nếu không, trang ở trạng thái chờ và không mượn số của kỳ đã quay.
- Kết luận, giọng câu và giờ khoá in từ tệp; trang không viết cứng «hơn» hay «không hơn».

## Menu

Hai nhóm rail «Thống kê LOTO» và «Thống kê Đặc Biệt» gộp thành một nhóm «Thống kê» với ba cụm theo thứ tự đọc: Tổng quan
(trang mới) → Đặc Biệt → LOTO. Rail còn sáu nhóm: Kết quả → Vietlott → Thống kê → Soi cầu → Dự báo → Nghiên cứu & công cụ.
Nhóm «Dự báo» mở bằng cụm «Kỳ tới» với trang mới. `statistics.html` và `thong-ke-tong-hop.html` (trang cũ đã gỡ) nay chuyển
sang `thong-ke.html` qua `RETIRED_PAGES`.

Tìm kiếm toàn trang (`app_shell.global_search_html`) nay đọc `SITE_NAV_SECTIONS` và ghép tên cụm vào chuỗi tìm: trước kia
«thống kê loto» khớp tên nhóm «Thống kê LOTO»; nhóm gộp xong thì từ «loto» chỉ còn nằm trong tên cụm, và thiếu bước này cụm
LOTO không ra đủ năm trang (`tests/frontend/search.test.mjs`).

## Kiểm chứng

- `tests/pages/test_next_draw_page.py` (9 phép) và `tests/pages/test_stats_overview.py` (10 phép); thử đột biến 22 lần,
  mỗi đột biến làm đúng phép kiểm của nó đỏ (bỏ một danh sách khỏi bố cục, đảo thứ tự phần, nhận sổ của kỳ đã quay, viết cứng
  giờ khoá, viết cứng kết luận, nới ngưỡng đồng thuận, đếm trùng số trong một danh sách, bỏ thẻ danh sách vắng, đổi luật trúng,
  thêm `title` vào SVG, lệch định nghĩa gan, đổi bậc tự do χ², đổi công thức cặp lộn, đổi mức màu z, bỏ giọng câu khi có ô
  dưới ngưỡng, bỏ một liên kết của nhóm menu).
- Soi trên Chromium: 1440 px sáng và tối, 390 px; không tràn ngang, không lỗi console. Chữ trục biểu đồ khoảng vắng phóng
  to trên màn hẹp, cột đầu/đuôi giới hạn bề rộng để chữ không phình trên màn rộng.
- Dựng lại trên cùng dữ liệu ra cùng tệp từng byte (trang không in giờ dựng).
- Bộ kiểm Python đầy đủ chạy một lượt: 4 472 phép đạt, 8 phép đỏ.
  - 1 phép do tài liệu này chưa có trong mục lục `documentation/README.md`.
  - 7 phép điểm bất động của `write_page`: lượt chạy bắt đầu trước khi đổi tìm kiếm và bọc lại khung, nên so trang cũ với
    mã mới.
  - Sau khi sửa, chạy lại `tests/site`, `tests/web`, `tests/pages`, `tests/repo`, `tests/pipeline` trên trạng thái cuối:
    2 114 đạt.
- Frontend 317/317.
- Chromium:
  - `check_ui_browser` 176 trạng thái, `check_dashboard_browser` 28, `check_bridge_workspace_browser` 104,
    `check_vietlott_navigation_browser` 24;
  - `check_stat_tables_browser` không lỗi;
  - 13 phép kiểm khổ điện thoại đạt.
- Chưa chạy bốn kịch bản chốt phát hành: thay đổi không chạm dữ liệu hay mô hình, và các kịch bản ấy huấn luyện lại rồi ghi
  đè `data/`.
