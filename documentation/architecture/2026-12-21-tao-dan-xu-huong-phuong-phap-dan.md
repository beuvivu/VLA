# Tạo dàn, Xu hướng Đặc Biệt và Dàn Đặc Biệt theo phương pháp — 21-12-2026

Ngày 21-12-2026 chủ dự án yêu cầu bóc tách các tính năng VLA chưa có của một trang tạo dàn số công khai (gọi dưới đây là
trang tham chiếu) và viết thuật toán để chúng chạy đúng như thế. Trang tham chiếu được đọc tĩnh từ mã đã giải rối. Không
chạy mã của nó, không đăng nhập, không dò trang quản trị hay API. Mọi thuật toán dưới đây do VLA viết lại. Trang xuất bản
của VLA không nêu tên trang tham chiếu.

Ba trang mới:

| Trang | Nhóm menu | Mô-đun tính | Trình dựng | Mã trình duyệt |
| --- | --- | --- | --- | --- |
| `docs/tao-dan.html` «Tạo dàn» | Nghiên cứu & công cụ › Tiện ích | `soi_cau.number_sets` | `pages.build_number_tools` | `web/templates/number_tools.js` |
| `docs/xu-huong-dac-biet.html` «Xu hướng Đặc Biệt» | Thống kê › Đặc Biệt | `stats.special_trend` | `pages.build_special_trend` | `web/templates/special_trend.js` |
| `docs/dan-dac-biet.html` «Dàn Đặc Biệt theo phương pháp» | Dự báo › Tham khảo theo lịch sử | `forecast.special_methods` | `pages.build_special_methods` | `web/templates/special_methods.js` |

Phần không làm: ô kết quả trực tiếp (VLA có trang Live), bộ đếm lượt xem, ủng hộ, trang quản trị và lớp chống máy của nó.
Thẻ thống kê của trang tham chiếu không cần trang riêng: VLA đã có số liệu ấy trong nhóm «Thống kê», trừ bảng theo 15 bộ số,
được thêm ngày 22-12-2026 (mục 4).

## 1. Tạo dàn

Mười thẻ. Mọi phép tính tập chạy trong trình duyệt; Python
(`soi_cau.number_sets`) dựng các dàn mẫu và các tiêu chí đọc sổ, và bộ kiểm buộc bản JS trùng bản Python.

| Thẻ | Việc |
| --- | --- |
| Đầu · đuôi · tổng | Chọn đầu, đuôi, tổng (hàng đơn vị của tổng hai chữ số) hoặc nhập bộ số. Kết hợp = giao các điều kiện đã chọn, Lấy hết = hợp, Loại hết = phần bù của hợp trong 100 số; ô Thêm và Bỏ áp sau cùng. |
| Chạm · tổng | Chạm d là 19 số có chữ số d ở hàng chục hoặc hàng đơn vị. Chỉ chạm, giao, hợp, phần bù. |
| Bộ số | Bộ của ab gồm ab, ba và các số thay một hay cả hai chữ số bằng bóng (cộng 5): bộ 03 là 03 30 08 80 53 35 58 85. Tra nhanh bộ của một số. |
| Ghép chạm | Ghép trong (mọi số tạo từ hai chữ số đã chọn, kể cả kép), ghép ngoài (đúng một chữ số đã chọn, cả hai chiều), chạm ghép tổng. |
| Dàn mẫu | 56 dàn mẫu trong năm nhóm (tài/xỉu/chẵn/lẻ; kết hợp đầu đuôi; hiệu; kép, dư chia 3, trong/ngoài; 12 con giáp theo số chia 12). Lấy hết = hợp, Lấy trùng = giao, Mẫu chọn cuối. |
| Loại theo thống kê | Bỏ khỏi dàn gốc các số thuộc tiêu chí đã chọn: 14 dàn mẫu cố định, lô gan từ 10 kỳ, lô về hai kỳ liền, Đặc Biệt gan từ 150 kỳ, và gan của chạm, đầu, đuôi, tổng hai số cuối Đặc Biệt theo ba chế độ ngưỡng. Mô tả tiêu chí đổi khi nhấp hoặc nhận tiêu điểm, không theo rê chuột. |
| Ghép hai dàn | Lấy trùng, lấy hết, loại hết, dàn 1 bỏ dàn 2 và ngược lại; đảo dàn 1 sang dàn 2 (số lộn). |
| Mức số | Đếm mỗi số có mặt bao nhiêu lần trong các dàn dán vào (mức 0 … mức k), hợp dàn, tần suất chữ số 0–9, rút ngẫu nhiên. |
| Dàn 3D/4D | Ghép thẳng từ càng, ghép chồng (CD + DE → 3D, BC + CD + DE → 4D), tách dàn 3D/4D thành càng và từng cặp vị trí. |
| Ghép xiên | Mọi bộ xiên 2, 3, 4 từ một dàn LOTO, bốn kiểu dấu nối. |

Tiêu chí đọc sổ (`number_sets.history_criteria`) tính trên toàn sổ kết quả tới kỳ mới nhất: gan là số kỳ chưa về tính tới kỳ
ấy, chạm gan theo chế độ là chữ số vắng cả ở đầu lẫn đuôi từ ngưỡng của chế độ (10, 12, 15 kỳ), đầu/đuôi/tổng gan là vắng
hơn ngưỡng (10, 15, 20 kỳ).

Chỗ VLA làm khác trang tham chiếu (cố ý):

- «Lấy hết» và «Loại hết» của thẻ Chạm · tổng: ở trang tham chiếu, khi ô bộ số trống, điều kiện rỗng đúng với mọi số nên
  «Lấy hết» trả cả 100 số. VLA lấy hợp của các điều kiện ĐÃ nhập và phần bù của hợp ấy; không có điều kiện nào thì kết quả
  rỗng.
- Số nhập vào được bỏ trùng. Số đếm của ba dàn dư chia 3 và nhãn «Tổng tài» in đúng tập mà chúng chứa.
- Ghép xiên từ chối kết quả quá 30 000 bộ để trình duyệt không treo. Tách dàn 4D đọc thêm «càng 3D».
- Tiêu chí «LOTO hot» lấy từ ô nhập tay. Trang tham chiếu điền sẵn ô ấy bằng danh sách lấy từ máy chủ của nó. Danh sách ấy
  không kèm công thức nên VLA không dựng lại được. Nút «Chuẩn hoá số» làm đúng việc của trang tham chiếu.

## 2. Xu hướng Đặc Biệt

Bảng năm chữ số của giải Đặc Biệt, kỳ mới nhất ở trên; mỗi vị trí có mười cột cho chữ số 0–9. Ô tròn là chữ số đã về ở vị trí
ấy; ô khác ghi số kỳ tính tới lần về gần nhất trước đó. Đường nối các ô tròn của cùng một vị trí vẽ bằng SVG; màu tô mỗi cột
từ kỳ về gần nhất trở xuống. Chọn số kỳ (10 … 3 000, `?ky=`), bật tắt từng vị trí, số, đường, màu, cỡ chữ. Dưới bảng: tần
số, không xuất hiện lâu nhất, trung bình không xuất hiện, liên tiếp tối đa; bản đồ nhiệt tần suất (đỏ từ 1,25 lần mức trung
bình, xám từ 0,75 lần trở xuống) và gan hiện tại (viền từ 10 kỳ, đen từ 20 kỳ).

Chỗ VLA làm khác trang tham chiếu:

- Số kỳ chưa về đếm trên toàn sổ (`special_trend.omissions`), không dừng ở mép bảng: hàng cuối của bảng 30 kỳ in đúng gan
  thật.
- Trung bình không xuất hiện = (số kỳ − số lần về) ÷ (số lần về + 1): chia các kỳ không về đều cho các quãng giữa những lần
  về. Tần suất của bản đồ nhiệt đếm trên đúng số kỳ đang chọn. Nhãn ghi «kỳ», không ghi «ngày».

Thẻ «Gan theo vị trí» của `thong-ke.html` dùng cùng định nghĩa gan (phép kiểm so hai bản trên lịch sử ngẫu nhiên).

## 3. Dàn Đặc Biệt theo phương pháp

`forecast.special_methods` (bước pipeline ngay sau `cage_bayes`) ghi `data/forecast/special_methods/latest.json`; trang
`dan-dac-biet.html` đọc tệp ấy. Mười hai phương pháp chọn dàn hai số cuối Đặc Biệt:

| Khoá | Phương pháp | Điểm |
| --- | --- | --- |
| `v1` | Gan và tần suất | phần gan + 5 × số lần về 30 kỳ + 100 × tỉ lệ về toàn sổ |
| `v2` | Thêm 100, 365 kỳ và cùng thứ | như V1, thay tỉ lệ toàn sổ bằng tần suất kỳ 31–100, 101–365 và cùng thứ |
| `v3` | Gan nặng hơn | gan nguyên (11–99 kỳ) hoặc gấp đôi phần gan V1 (từ 100 kỳ) + bốn tần suất |
| `v4_1`, `v4_2`, `v4_3` | Lọc gan ba mức | xếp theo V3 rồi đẩy xuống cuối số có chạm, đầu, đuôi hay tổng gan quá ngưỡng (10/10, 12/15, 15/20) |
| `v5` | Tự chọn trọng số | thử 32 bộ trọng số trên 150 kỳ trước kỳ cần đoán, giữ bộ đưa số về vào top 50 nhiều nhất |
| `v7` | Phạt gan dài và về dồn | V3 trừ 0,8 × (gan − 29) từ gan 30 và trừ (số lần về 30 kỳ − 5) từ 6 lần |
| `v8` | Tần suất × đà × gan × thứ | tích bốn nhân tố; nhân tố gan so với quãng chưa về dài nhất của chính số ấy |
| `consensus` | Đồng thuận V1–V5 | dàn k số: mỗi số một phiếu khi lọt top k của V1, V2, V3, V4 khuyến cáo, V5; xếp theo phiếu rồi tổng thứ hạng |
| `union` | Dàn hợp V1–V5 | hợp top k của năm phương pháp ấy (k … 5k số) |
| `msme` | Dàn động 30–50 số | trạng thái trượt của dàn 40 số đơn giản (0, 1, từ 2 kỳ) nhân với nhân tố gan, chu kỳ, cùng thứ, đầu đuôi; cỡ dàn đổi theo trạng thái và độ tách điểm |

Các phương pháp xếp hạng có dàn 10, 20, 36, 40, 50, 64 số; `msme` tự chọn cỡ. Hoà điểm xếp theo số nhỏ hơn (sắp xếp ổn
định trên điểm làm tròn 9 chữ số).

### Đi tiến và kiểm định

Mỗi kỳ t từ kỳ thứ 365 (05-01-2016) chỉ dùng các kỳ trước nó: bảng tiền tố đếm tần suất, gan, gan chữ số đầu/đuôi/tổng,
quãng chưa về dài nhất đều tính tới t − 1. Phép kiểm `test_a_later_draw_never_changes_an_earlier_score` đổi một kỳ ở giữa và buộc mọi điểm
trước kỳ ấy giữ nguyên.

Với mỗi cặp phương pháp × cỡ dàn (67 cặp): số lần trúng so với chọn bừa cùng cỡ, p hai phía chính xác (nhị thức; dàn đổi cỡ
theo kỳ dùng Poisson-nhị thức), và chuỗi trượt dài nhất so với xác suất chọn bừa có chuỗi dài như thế trở lên (quy hoạch
động). Holm hiệu chỉnh riêng cho p số lần trúng và cho p chuỗi trượt trên cả 67 cặp. Câu kết luận đầu trang in TỪ hai họ p
ấy (`special_methods.verdict`), không viết cứng.

Trang có bảng thành tích theo năm cửa sổ (30, 60, 90, 180, 365 kỳ) và toàn bộ, 60 kỳ gần nhất (hạng của số về hoặc cỡ dàn),
và ma trận mọi phương pháp × cỡ dàn (tỉ số trúng thật ÷ chọn bừa; ô có p sau Holm dưới 0,05 được tô). Chọn phương pháp, cỡ
dàn và ô ma trận đổi địa chỉ (`?pp=`, `?muc=`); «Chép dàn» chép dàn đang chọn.

Chỗ VLA làm khác trang tham chiếu:

- Kỳ tới là kỳ quay thật kế tiếp theo giờ Việt Nam (bỏ ngày nghỉ của `data/non_draw_days.json`); không cộng lệch 18:30.
  Hàm `core.calendar_alignment.next_draw_date` là bản duy nhất (chuyển từ `forecast.multi_hit_forecast`, để mô-đun không
  kéo theo scikit-learn), dùng chung với `prediction_board` và `daily_forecast`.
- V8: quãng chưa về dài nhất gồm cả gan hiện tại, số chưa về lần nào lấy cả độ dài sổ; vì thế tỉ số gan không vượt 1 và
  nhánh dành cho tỉ số lớn hơn 1 không bao giờ chạy, đã bỏ.
- Đồng thuận ở cỡ k dùng top k của từng phương pháp.
- Kiểm định bắt đầu ở kỳ 365, nên các nhánh dành cho lịch sử ngắn (dưới 365 kỳ) không bao giờ chạy và đã bỏ.

### Không vào tổ hợp

Đây là mô tả lịch sử. Dàn không vào tổ hợp xác suất, không vào sổ đăng ký mô hình. Số đo ngày 21-12-2026 (3 938 kỳ đi
tiến): không cặp nào trúng khác chọn bừa (p Holm nhỏ nhất bằng 1), chuỗi trượt dài nhất cũng trong mức của chọn bừa (p Holm
nhỏ nhất 0,79). Muốn coi một phương pháp là mô hình thì phải qua `scripts/research/benchmark_probability_models.py` như mọi ý
tưởng khác.

### Trong sổ phỏng đoán — 24-12-2026

`prediction_board.SOURCES` có danh sách `special-methods`: mười hai dàn của kỳ tới ở cỡ `DEFAULT_LEVEL` = 36, khoá lúc 18:10,
trang Live chấm từng kỳ. Vào sổ là để ĐO, không phải để dự đoán: thành tích của dàn đi cùng mọi danh sách khác trong khối
«Thành tích qua các kỳ đã quay». Mục mang `name` (tên đầy đủ) và `query` (mở đúng dàn trên trang nguồn); mục Đặc Biệt có `name`
là dàn, trang Live hiện các số của nó thay vì tra cầu. Chi tiết:
`documentation/qa/2026-12-21-tao-dan-xu-huong-phuong-phap-dan.md`, mục «Dàn vào sổ phỏng đoán».

Đổi định nghĩa một phương pháp, `LEVELS` hay `START` thì tăng `VERSION`.

## 4. Thống kê theo 15 bộ số — 22-12-2026

Bảng `#sp-bo` nằm trên hai trang có sẵn: `cau-giai-dac-biet.html` (hai số cuối Đặc Biệt) và `cap-lon-loto.html` (LOTO).
`thong-ke.html` có liên kết tới từng bảng. Mã ở `renderFamilies` của `web/templates/stat_pages.js`. Bộ lấy từ bảng tra
`BO_LOOKUP` của các trang ấy, và phép kiểm so nó với `core.number_reference.unique_bo_catalog`: 10 bộ có 8 số, 5 bộ có 4 số.

| Cột | Cách tính |
| --- | --- |
| Lượt trong dải | tổng lượt của mọi số trong bộ, trên dải kỳ đang chọn |
| Mức chọn bừa | số kỳ trong dải × số giải được đếm mỗi kỳ (Đặc Biệt 1, LOTO 27) × cỡ bộ ÷ 100 |
| 7, 10, 30, 100 kỳ cuối | tổng lượt của bộ trong các kỳ gần nhất, lùi từ kỳ cuối của dải; sổ ngắn hơn cửa sổ thì in «—» |
| Bộ chưa về | số kỳ chưa về nhỏ nhất trong các số của bộ, tức số kỳ kể từ lần gần nhất một số bất kỳ của bộ về |
| Số gan nhất | số kỳ chưa về lớn nhất trong bộ, kèm số ấy; hoà thì lấy số nhỏ hơn |

Hai cột cuối là «gan nhỏ / gan lớn nhất» của trang tham chiếu, đổi tên cho rõ và in kèm số. Cột «Mức chọn bừa» là phần VLA
thêm: cỡ bộ khác nhau nên không so lượt trần được. Số kỳ chưa về đếm trên toàn sổ tới kỳ cuối của dải, không dừng ở mép dải.

Phần còn lại của thẻ thống kê ở trang tham chiếu và chỗ có nó trong VLA:

| Trang tham chiếu | VLA |
| --- | --- |
| Bảng 100 số: số kỳ vắng, tần suất theo cửa sổ | «Chu kỳ Đặc Biệt», «Tần suất Đặc Biệt», «Lô gan», «Tần suất LOTO»; cửa sổ là dải kỳ đang chọn |
| Về nhiều gần đây, lâu chưa về | `thong-ke.html` |
| Đầu, đuôi | «Đầu đuôi LOTO»; hai vị trí cuối của «Xu hướng Đặc Biệt» |
| Tổng | «Đặc Biệt theo tổng», «Đầu đuôi LOTO» |
| Chi tiết một số: lần về gần nhất, vắng hiện tại, vắng dài nhất | cột của «Chu kỳ Đặc Biệt» và «Lô gan» |

Ba thứ VLA không bày như trang tham chiếu:

- thứ tự xếp theo «độ nhiệt»: máy chủ của trang ấy trả sẵn con số, không thấy công thức nên không dựng lại được;
- thẻ gộp sáu cửa sổ cho một số: VLA đổi dải kỳ trên trang Tần suất;
- gan lớn nhất trong từng đầu, đuôi, tổng: VLA in số kỳ chưa về của cả nhóm, còn từng số thì đọc ở «Chu kỳ Đặc Biệt» và
  «Lô gan».

Kiểm chứng: `documentation/qa/2026-12-21-tao-dan-xu-huong-phuong-phap-dan.md` (mục 1–3) và
`documentation/qa/2026-12-22-thong-ke-15-bo-so.md` (mục 4).
