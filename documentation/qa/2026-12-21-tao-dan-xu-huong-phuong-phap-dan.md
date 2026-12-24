# Kiểm chứng ba trang Tạo dàn, Xu hướng Đặc Biệt, Dàn Đặc Biệt theo phương pháp — 21-12-2026

Thiết kế và các chỗ cố ý làm khác trang tham chiếu:
[`architecture/2026-12-21-tao-dan-xu-huong-phuong-phap-dan.md`](../architecture/2026-12-21-tao-dan-xu-huong-phuong-phap-dan.md).

## Số đo trên sổ thật

Sổ kết quả tới kỳ 21-12-2026 (4 303 kỳ). `forecast/special_methods.py` chạy 2,9 giây, đi tiến 3 938 kỳ (05-01-2016 →
21-12-2026), dàn cho kỳ 22-12-2026.

| Phương pháp (dàn 36 số) | Trúng | Chọn bừa kỳ vọng | p hai phía | p sau Holm | Chuỗi trượt dài nhất |
| --- | --- | --- | --- | --- | --- |
| V1 | 1 418 | 1 417,7 | 1 | 1 | 18 |
| V2 | 1 431 | 1 417,7 | 0,666 | 1 | 16 |
| V3 | 1 430 | 1 417,7 | 0,690 | 1 | 18 |
| V4 lọc gan cơ bản | 1 402 | 1 417,7 | 0,607 | 1 | 15 |
| V4 khuyến cáo | 1 407 | 1 417,7 | 0,727 | 1 | 15 |
| V4 an toàn | 1 397 | 1 417,7 | 0,496 | 1 | 16 |
| V5 | 1 410 | 1 417,7 | 0,803 | 1 | 16 |
| V7 | 1 417 | 1 417,7 | 0,987 | 1 | 17 |
| V8 | 1 441 | 1 417,7 | 0,445 | 1 | 23 |
| Đồng thuận | 1 422 | 1 417,7 | 0,894 | 1 | 16 |
| Dàn hợp (cỡ đổi theo kỳ) | 2 320 | 2 339,6 | 0,524 | 1 | 9 |
| Dàn động 30–50 số | 1 657 | 1 660,4 | 0,922 | 1 | 15 |

Trên cả 67 cặp phương pháp × cỡ dàn: p nhỏ nhất 0,054 (V4 an toàn, dàn 50: 1 908 so với 1 969), sau Holm bằng 1; p chuỗi
trượt nhỏ nhất 0,012 (V2, dàn 64, trượt liền 12 kỳ), sau Holm 0,79. Trang in câu kết luận từ hai họ p ấy: không phương pháp
nào trúng khác chọn bừa, chuỗi trượt cũng trong mức của chọn bừa.

## Dàn chốt trước giờ quay so với điểm đi tiến

Dàn cho kỳ 22-12-2026 nằm trong commit `335f53f10`, đẩy lên lúc 20:19 ngày 21-12, tức gần một ngày trước giờ quay. Kỳ ấy về
22. Tệp số đo tính lại sau kỳ 22-12 chấm đúng dàn đã chốt ở cả 22 mục: thứ hạng của số 22 theo chín phương pháp xếp hạng, sáu
dàn đồng thuận, sáu dàn hợp (cả cỡ dàn) và dàn động 43 số. Một kỳ không nói gì về tỉ lệ trúng; nó chỉ cho thấy phép chấm đi
tiến dùng đúng thứ trang đã in trước giờ quay.

## Phép kiểm

| Tệp | Số phép | Canh |
| --- | --- | --- |
| `tests/soi_cau/test_number_sets.py` | 10 | dàn mẫu đúng định nghĩa, gan chữ số và tiêu chí đọc sổ so với phép đếm trực tiếp |
| `tests/frontend/number-tools.test.mjs` | 11 | kết hợp / lấy hết / loại hết khớp phép vét cạn trên 300 bộ điều kiện; chỉ có ô Thêm thì không trả 100 số; bộ số, ghép chạm, mức, 3D/4D, xiên, loại theo thống kê; trang dựng trùng bản Python |
| `tests/stats/test_special_trend.py` | 21 | số kỳ chưa về so với cài đặt ngây thơ, thống kê cửa sổ, làm tròn, ngưỡng màu, thứ tự chữ số khi đọc sổ |
| `tests/frontend/special-trend.test.mjs` | 6 | bảng, bản đồ nhiệt, câu tóm tắt trùng bản Python ở bốn cỡ cửa sổ và trên sổ ngắn hơn cửa sổ; `?ky=`, công tắc; đường nối qua đúng ô tròn |
| `tests/forecast/test_special_methods.py` | 39 | mọi phương pháp so với cài đặt ngây thơ đọc sổ từ kỳ mới về cũ trên 11 kỳ đích, mọi nhánh được chạy tới; V5 từng bộ trọng số; dàn động; không nhìn trước (đổi kỳ 470 không đổi điểm nào trước nó); phân phối chính xác, Holm, chuỗi trượt bằng vét cạn; câu kết luận; ghi tệp tất định |
| `tests/pages/test_special_methods_page.py` | 17 | trang in đúng tệp số đo, mọi kiểu dàn, bảng 60 kỳ, ma trận, làm tròn số nguyên, không có `title`, không có chuỗi định danh kho |
| `tests/frontend/special-methods.test.mjs` | 6 | trình duyệt dựng lại trùng bản in sẵn ở mọi lựa chọn, `?pp=`/`?muc=`, bấm ô ma trận, chép dàn (thành công và hỏng) |
| `tests/pages/test_stats_overview.py` | +3 | thẻ «Gan theo vị trí» của `thong-ke.html` cùng định nghĩa gan với trang Xu hướng; trang tổng quan dẫn tới đủ mười trang của nhóm Thống kê |

## Đột biến

| Phần | Bị bắt | Ghi chú |
| --- | --- | --- |
| `forecast/special_methods.py` | 83/83 | lượt cuối; các lượt trước để sống đột biến ở ngưỡng V5, V8, dàn 40 số đơn giản, nhân tố trạng thái của dàn động và độ dài 60 kỳ, mỗi chỗ đã có phép kiểm riêng |
| `pages/build_special_methods.py` + `special_methods.js` | 39/41, rồi 4/4 | một lỗ thật (đệm chữ số của độ tách điểm, đã thêm phép kiểm) và một đột biến tương đương, thay bằng đột biến mạnh hơn |
| `soi_cau/number_sets.py` + `number_tools.js` | 35/36 | đột biến còn lại tương đương: `combine` đã trả tập rỗng trước nhánh bị đổi |
| `stats/special_trend.py` + `special_trend.js` | 20/21 | đột biến còn lại tương đương: ô ở hàng về lần đầu là ô tròn, không vào nhánh tô màu |
| Thẻ «Gan theo vị trí» của `build_stats_overview.py` | 10/10 | |

Lượt đầu cho Tạo dàn và Xu hướng để sống bốn đột biến. Hai đột biến không tương đương chỉ ra hai lỗ của bộ kiểm: thứ tự
năm chữ số khi đọc sổ, và câu tóm tắt khi sổ ngắn hơn cửa sổ (số lần trung bình có phần lẻ). Lỗ thứ ba là trường hợp chỉ có
ô Thêm, chính là chỗ VLA làm khác trang tham chiếu. Cả ba đã có phép kiểm.

## Trình duyệt

Chromium, ba cỡ (1 440 × 1 000, 390 × 844, nền tối), trang thật trong `docs/` sau khi bọc khung:

- `dan-dac-biet.html`: không tràn ngang, dàn 36 số, 60 hàng thành tích, ô «Đồng thuận · 36» được nhấn. Chọn V5 dàn 10 đổi
  địa chỉ thành `?pp=v5&muc=10`. Bấm ô dàn động: 43 số, ô cỡ dàn khoá, `?pp=msme`. «Chép dàn» ghi đúng 43 số vào bộ nhớ tạm.
  `?pp=union&muc=64` mở dàn hợp 96 số với cột «Cỡ dàn».
- `tao-dan.html`: mười thẻ, không tràn ngang; đầu 3 + đuôi 7, lấy hết: 19 số; loại theo hai tiêu chí: 86 số; xiên 3 từ bốn số:
  bốn bộ.
- `xu-huong-dac-biet.html`: năm đường nối, điểm đầu đúng tâm ô tròn; `?ky=150` đổi bảng và câu tóm tắt; tắt một vị trí còn
  bốn đường; 3 000 kỳ dựng trong khoảng 0,4 giây.

Không lỗi console ở cả ba trang.

Ở màn 320px, ô chọn phương pháp từng cắt nhãn dài nhất: «V2 · thêm 100, 365 kỳ và cùng thứ» cần 276px trong khi ô rộng 254px
(`tests/web/test_phone_controls_browser.py`). Ba nhãn đã rút gọn: «V2 · 365 kỳ và cùng thứ», «V7 · phạt gan dài, về dồn»,
«V8 · tần suất, đà, gan, thứ». Nhãn dài nhất nay cần 220px. Mô tả đủ của từng phương pháp vẫn in ngay dưới ô chọn.

## Tích hợp

- Menu: Xu hướng Đặc Biệt (Thống kê › Đặc Biệt), Dàn Đặc Biệt theo phương pháp (Dự báo › Tham khảo theo lịch sử), Tạo dàn
  (Nghiên cứu & công cụ › Tiện ích). `refresh_navigation.py` bọc lại mọi trang; `site_assets.py --check` xanh.
- Danh mục bằng chứng có mục cho cả ba trang; hai trang thuộc nhóm làm việc có khối hướng dẫn riêng.
- Pipeline: `forecast/special_methods.py` sau `cage_bayes`; ba trình dựng sau `build_stats_overview`.
- `core.calendar_alignment.next_draw_date` là bản duy nhất của hàm kỳ tới.
- `stats.special_trend` tự đọc cột Đặc Biệt của `xsmb.csv`. Bản đầu mượn `load_draws` của `soi_cau`, mà `soi_cau` đã dùng hiệu
  chỉnh đa kiểm của `stats`, nên hai gói phụ thuộc vòng (`tests/repo/test_src_layout.py` bắt được). Đừng gộp lại hai hàm đọc.

## Dàn vào sổ phỏng đoán — 24-12-2026

Mười hai dàn của kỳ tới nay là một danh sách của sổ phỏng đoán (`special-methods`, nhóm «Dàn số»). Sổ khoá lúc 18:10 giờ
Việt Nam như mọi danh sách khác, và trang Live chấm chúng ngay khi Đặc Biệt về.

- Mỗi mục là một dàn ở cỡ 36, đúng cỡ trang mở sẵn (`special_methods.DEFAULT_LEVEL`). Dàn hợp có số con riêng của nó (64 ở kỳ
  24-12) và dàn động tự chọn cỡ (35). Trang và sổ đọc cùng một hàm `special_methods.next_numbers`.
- Mục trúng khi hai số cuối Đặc Biệt nằm trong dàn. Xác suất chọn bừa bằng số con của dàn chia 100.
- Trang Live: bấm tên một dàn thì hiện đủ các số, kèm câu «Đặc Biệt về … có / không có trong dàn» khi đã quay, và liên kết mở
  đúng dàn ấy trên `dan-dac-biet.html`. Mục là dàn thì không tra cầu đang chạy: tra cầu cho cả 36 số sẽ ra hầu hết mọi cầu.
  Hàng kỳ sắp quay đếm số trùng theo con số, vì tên dàn kỳ nào cũng như nhau.
- Trang «Dự đoán kỳ tới»: nhóm «Dàn số» trong phần Đặc Biệt, sau soi cầu; mỗi dàn là một liên kết. Bản đồ đồng thuận vẫn chỉ
  đếm danh sách nêu tối đa hai số. Nhóm không có thẻ nào thì không in tiêu đề.
- Nguồn không khai đúng kỳ đích thì bị bỏ và ghi lý do vào `missing`, như mọi nguồn khác.

Ảnh hưởng tới phép kiểm chung của khối «Thành tích qua các kỳ đã quay»: mỗi kỳ danh sách này kỳ vọng trúng 4,6/12 mục, độ
lệch chuẩn 2,8 vì các dàn chồng nhau nhiều. Độ lệch chuẩn của tổng mọi danh sách trong một kỳ tăng từ 7,3 lên 7,7 mục (sổ
23-12) và từ 7,5 lên 7,9 (sổ 24-12), nên dàn không lấn át phép kiểm. Danh sách mới đứng cuối trong bảng tính, p của các danh
sách cũ giữ nguyên; Holm có thêm một danh sách.

Kiểm chứng: 35 đột biến (19 Python, 16 JavaScript) đều bị phép kiểm bắt, thêm một đột biến cho nhóm trống. Chromium ở hai cỡ
màn (1 280 nền sáng, 390 nền tối): không lỗi, không tràn ngang; liên kết của dàn V4 khuyến cáo, dàn hợp và dàn động mở đúng
36, 64 và 35 số.

Sổ đã khoá trước đợt này không có danh sách ấy. Đừng dựng bù bằng `--backfill-from-git`: lệnh ấy không đè sổ đã có, và thành
tích của dàn chỉ tính từ kỳ đầu tiên nó được khoá trước giờ quay.
