# Lô VIP, các bảng «A → B» và khung căn cứ trang chủ in sai xác suất — 25-12-2026

Tiếp theo đợt sửa hai tác tử cùng ngày ([ghi chú](2026-12-25-do-tin-ba-tac-tu.md)). Chủ dự án yêu cầu sửa Lô VIP theo cùng
cách và sửa triệt để, nên đợt này rà lại mọi nơi trong kho in một xác suất hay tỉ lệ cho kỳ sau. Bốn nơi sai, đều đã sửa.

## 1. Lô VIP

**Lỗi.** Mỗi con của Lô VIP in xác suất hiệu chỉnh Platt của mô hình. Xác suất ấy chưa bao giờ phải chứng minh nó sát kết quả
hơn mức nền 2,97% (một con bất kỳ về ≥ 2 nháy khi quay công bằng). Kỳ 25-12-2026 trang in 3,48% cho số 01.

**Số đo.** Đi tiến 3 880 kỳ, mỗi kỳ năm con, so với việc in mức nền cho cả năm con:

| Xác suất | Hơn nền (nat mỗi kỳ) | z | Cao nhất so với nền |
| --- | ---: | ---: | ---: |
| Số thô của mô hình (đã in tới nay) | −0,00088 | −2,05 | 1,241 lần |
| Theo luật tin, thẩm định 365 kỳ | −0,0000004 | −0,19 | 1,0004 lần |

Có 323 lượt số thô cao hơn nền từ 5% trở lên. Cộng lại chúng hứa 10,5 lượt trúng, thực tế trúng 5.

**Sửa.** Dùng đúng luật tin của kho: `p = độ tin × thô + (1 − độ tin) × nền`, độ tin = `ml_train.model_trust`, đo trên 365 kỳ
đã chấm gần nhất, dưới 60 kỳ thì bằng 0. Mỗi kỳ trong quá khứ cũng được tính bằng độ tin đo từ các kỳ trước nó.

- Năm con và thứ tự của chúng không đổi: chúng xếp theo điểm của mô hình. Kỳ 25-12-2026 vẫn là 01, 59, 99, 50, 29, và cả năm
  cùng in 2,97%.
- `vip.json` lên bản 11: thêm khối `trust`, thêm `raw_probability` cho từng con và `raw_predicted` cho phần đi tiến. Sổ bản 10
  bị từ chối vì không có độ tin.
- Trang nói độ tin bằng lời ngay dưới năm con. Nhấp vào xác suất thì ngăn kéo in phép trộn bằng số thật.
- `BENCHMARK_VERSION`, `FROZEN_AT` và phép kiểm một lần giữ nguyên: cách chọn số không đổi.

Vì sao 365 kỳ. Với cửa sổ ngắn hơn, may rủi cho độ tin dương thường hơn:

| Cửa sổ thẩm định | Số kỳ có độ tin > 0 | Độ tin cao nhất | Số in cao nhất so với nền |
| --- | ---: | ---: | ---: |
| 180 kỳ | 44,1% | 0,044 | 1,0008 lần |
| 365 kỳ | 35,1% | 0,022 | 1,0004 lần |
| 730 kỳ | 30,7% | 0,015 | 1,0002 lần |

365 kỳ là cửa sổ mà hai tác tử thống kê đang dùng. Mọi cửa sổ đều cho độ tin 0 ở kỳ 25-12-2026.

## 2. Bảng «Đặc Biệt hôm trước → LOTO hôm sau»

**Lỗi.** Trang Dự đoán kỳ tới và Phòng nghiên cứu in «sau Đặc Biệt 56 thì 85 về 31,4%», trong khi 85 về 23,4% sau mọi Đặc Biệt.
Con số 31,4% là tỉ lệ thô 17/39 được kéo về nền bằng một độ co đặt tay: pipeline truyền `--prior-strength 60`. Kho có một bảng
khác cho đúng quan hệ ấy, bảng của trang chủ, với độ co học từ dữ liệu; ở đó ô này là 23,4%.

**Đo trên sổ công bằng.** 60 sổ giả lập, mỗi sổ 4 306 kỳ, không có quy luật nào. Bảng dưới là con số in cao nhất cả bảng so với
mức nền (trung vị, trong ngoặc là mức 95%). Con số đúng là 1,00:

| Bảng | Đặt tay 60 | Học theo hàng | Học chung | Học chung, có cổng FDR |
| --- | ---: | ---: | ---: | ---: |
| Đặc Biệt → LOTO | 1,45 (1,56) | 1,23 (1,37) | 1,00 (1,01) | 1,00 (1,00) |
| Đặc Biệt → Đặc Biệt | 5,23 (6,61) | 3,78 (5,36) | 1,00 (1,15) | 1,00 (1,00) |
| LOTO → LOTO | 1,18 (1,20) | 1,01 (1,02) | 1,00 (1,00) | 1,00 (1,00) |
| Độ trễ 1–28 kỳ, LOTO | 1,14 (1,18) | 1,00 (1,00) | 1,00 (1,00) | 1,00 (1,00) |
| Độ trễ 1–28 kỳ, Đặc Biệt | 4,04 (5,21) | 2,15 (4,28) | 1,00 (1,47) | 1,00 (1,00) |

**Sửa.** Mọi bảng «A → B» của kho đi qua một hàm, `stats.conditional_matrices.cell_evidence`:

- Mức nền là tỉ lệ của chính số được dự báo; p một phía chính xác; q là BH trên mọi ô của bảng.
- Một độ co chung cho cả bảng, học từ dữ liệu. Độ co chỉ được học khi bảng có ít nhất một ô q < 0,05. Chưa có ô nào thì mọi ô
  in đúng mức nền. Đây là luật «không có kỹ năng thì không tin» áp cho bảng.
- Không nơi gọi nào truyền độ co đặt tay nữa (`test_no_caller_forces_a_hand_set_strength`).
- Hai trang xếp theo p và in mức nền của từng số ngay cạnh. Trước đây trang Dự đoán kỳ tới in một mức nền cho mọi số.

Tín hiệu thật vẫn qua được cổng. Cài vào sổ một luật «sau Đặc Biệt 42, kỳ sau ra 96 với xác suất 30%»: q của ô ấy dưới 0,05 ở
98% số sổ. Con số sau co khi ấy chỉ là 1,98%, vì độ co chung cho 10 000 ô rất thận trọng. Cột q mới là chỗ phát hiện, còn việc
gọi đúng xác suất của một quy luật thật là phần của `forecast.special_rules`.

## 3. Khung «Căn cứ thống kê cho số …» của trang chủ

**Lỗi nặng nhất của đợt này.** Bấm vào một số Đặc Biệt trên trang chủ thì ô «Xác suất» in 100,0% cho 98 trong 100 số. Con số
đúng là 1,0%.

- Trang nhúng xác suất theo phần trăm (0,9999 nghĩa là 0,9999%). Mã trong trình duyệt lại đoán đơn vị theo độ lớn: lớn hơn 1 thì
  coi là phần trăm, còn lại thì nhân 100. Đặc Biệt nằm quanh 1% nên bị nhân 100 lần. LOTO ở 23,8% nên không lộ.
- Lỗi có ít nhất từ 01-09-2026. Xem lại bốn mốc 01-09, 01-10, 01-11 và 01-12: số ô Đặc Biệt in sai là 47, 52, 100 và 100.
- Dòng «Bằng chứng» in `ML=0.0126; cầu=1725; Đặc Biệt→x=0.020; …`: số thô của mô hình không kèm mức nền, và đặc trưng làm trơn
  `(c + 1)/(n + 10)` in như một tỉ lệ. Số 01 chưa về lần nào trong 39 lần sau Đặc Biệt 56, mà dòng ấy ghi 0,020.
- Mỗi đường cầu in «P:», là tỉ lệ trong mẫu đã làm trơn chứ không phải xác suất.
- Bảng «Báo cáo kiểm định» in tỉ lệ ngày trúng mà không có mốc: 95,0% ở 10 số LOTO, trong khi 10 số chọn bừa trúng 94,2% số ngày.
- Lời giải thích gắn nhầm khối. Ma trận «Điểm AI» được giải thích là tần suất. Hai bảng «hôm trước → hôm sau», bảng gan giải nhất
  và bảng tần suất tháng được giải thích là kiểm định mô hình. Bảng đường cầu mang lời của ô «Cầu đẹp nhất», còn khung căn cứ
  không có lời nào. Ở trang Độ tin cậy, thẻ «tổng – bóng – chạm» mang lời của thẻ «đuôi nóng».

**Sửa.** Con số in ra phải là số đếm được hoặc số đã qua luật tin, và xác suất chỉ có một đơn vị.

- Trang nhúng xác suất trong khoảng 0–1 và hàm in luôn nhân 100. Không chỗ nào đoán đơn vị nữa.
- Dòng «Bằng chứng» là số đếm, mỗi số kèm mức của kỳ quay công bằng, rồi tới phép trộn ra đúng con số đang in. Ví dụ số 31 của
  kỳ 25-12-2026: «ra 0/30 kỳ gần nhất, quay công bằng khoảng 0,3; gan 466 kỳ; 1913 cặp vị trí ghép ra số, trung bình mỗi số 1701;
  ra 3/39 lần sau Đặc Biệt 56, mức chung 1,00%. Xác suất = 0,001 × 1,01% (số thô của mô hình) + 0,999 × 1,00% (mức nền), rồi chia
  lại cho tổng 100 số bằng 100%.»
- Đường cầu ghi độ trễ, chuỗi hiện tại, điểm quy tắc và câu có sẵn số trúng trên cỡ mẫu. Cột «Tỷ lệ» của hai bảng cầu nổi bật
  nay đúng bằng cột «Trúng/Mẫu» (sáu ô trước đó lệch 0,1 điểm phần trăm), cột «Loại cầu» in tiếng Việt.
- Ba lý do «từng về …%» của Lô VIP cũng trích đặc trưng làm trơn; nay đếm thẳng từ sổ (`multi_hit_forecast.follow_reasons`).
- Hai bảng kiểm định có thêm mức «Chọn bừa» và p hiệu chỉnh Holm trên cả mười nhóm; câu kết luận in từ p ấy. Kỳ 25-12-2026: cả năm
  nhóm LOTO trúng mỗi ngày ít hơn chọn bừa (10 số: 2,13 so với 2,38 số); 10 số Đặc Biệt trúng 12/60 ngày, chọn bừa khoảng 6, p Holm
  0,15.
- Mỗi khối có lời giải thích của chính nó. Mọi con số đang hiện trên cả 47 trang được hỏi bằng chính mã của trang, trong Chromium.

**Vì sao lọt tới nay.** Phép kiểm cũ chỉ kiểm việc chọn số, không đọc con số trong khung. Lần rà đầu của chính đợt này cũng chỉ đọc
các bảng đã dựng, không bấm mở khung. Nay `tests/frontend/landing-selection.test.mjs` bấm đủ 200 số trên trang đang xuất bản và so
với tệp dự báo.

## 4. `DASHBOARD.md`

- **Nhãn sai ở mọi dòng.** Bảng «Phụ thuộc đa độ trễ» ghi «trước=trượt» cho cả 40 dòng, kể cả các dòng đo sau khi số ấy có về:
  mã so chuỗi `"1.0"` với `"1"`.
- **Câu không có bằng chứng.** Các bảng độ trễ, Markov và chuyển tiếp ghi «Tín hiệu tăng so với nền», «Quan hệ dương mạnh» cho
  những ô có q lớn. Nay mỗi dòng in tỉ lệ thô, số lần về trên cỡ mẫu, mức nền, ước lượng sau co, q và câu đọc suy từ q.
- **Điểm động lực in như xác suất.** Nay cột ấy là điểm so với nền, kèm câu nói rõ nó không phải xác suất dự báo.
- Hai bảng «Độ nâng chuyển tiếp» lặp lại bảng có điều kiện nên bỏ, thay bằng liên kết.

Trên sổ thật, q nhỏ nhất là 0,88 ở bảng độ trễ LOTO, 0,91 ở độ trễ Đặc Biệt, 0,68 ở Markov.

**Một workflow đỏ ngay sau khi gộp.** `dashboard-refresh.yml` tự soi nội dung bảng trước khi đẩy, và vẫn đòi cụm «Độ nâng so với nền»
mà đợt này đã bỏ. Bảng trên `main` không hỏng, vì bản mới nằm sẵn trong lần gộp, nhưng workflow ấy không làm việc được nữa. Phép kiểm
của nó chạy trên một bảng giả chép tay các cụm workflow đòi, nên hai bên lệch nhau mà vẫn xanh. Nay phép kiểm chạy khối lệnh ấy trên
bảng do trình dựng thật sinh ra. Từ 31-12-2026 workflow ấy đã gỡ: `update-data.yml` dựng bảng, còn
`tests/pages/test_markdown_dashboard.py` canh nội dung của nó.

## Đã xem và giữ nguyên

**Thành phần thống kê trong tổ hợp.** Nó cũng có thể xếp một số Đặc Biệt cao hơn nền tới 1,3 lần. Đo 102 kỳ từ 14-09-2026: ngang
nền (z = −0,07 ở Đặc Biệt, +0,11 ở LOTO). Phần nó làm lệch xác suất Đặc Biệt công bố không quá 1,3% (tức 1,000% thành nhiều nhất
1,013%). Đổi định nghĩa của nó thì mọi bộ học phải đếm lại số ngày đủ năm thành phần từ đầu, mà lợi ích chưa đo được.

**Các nơi khác đã rà và đúng:** các danh sách còn lại của sổ phỏng đoán, các bảng khác của trang chủ, `dashboard.html`, Độ tin cậy, Soi
đường, Tự học, Dàn Đặc Biệt, Chất lượng mô hình, README, trang Vietlott. Lần này rà cả các giá trị nhúng dạng JSON của mọi trang:
chỉ khung của trang chủ lưu xác suất theo phần trăm. Ba độ co đặt tay còn lại trong mã (`significance_stats`,
`research_legacy_extensions`, `research_firewall`) không có trang nào in ra.

## Kiểm chứng

- Độ tin từng kỳ được so với một cách tính viết riêng từ tổng dồn: lệch không quá 3,1·10⁻¹² trên 3 881 điểm.
- Bảng độ trễ và bảng Markov được đếm lại bằng vòng lặp thẳng; dòng độ trễ 1 của hai bảng trùng nhau.
- Cả 200 dòng «Bằng chứng» của kỳ 25-12-2026 được đếm lại thẳng từ `data/xsmb.csv`: không dòng nào sai.
- p của hai bảng kiểm định trùng `scipy.stats.binom.sf` (lệch không quá 2,3·10⁻¹⁶).
- Đột biến: 106/106 làm phép kiểm đỏ; cùng các phép kiểm ấy xanh hết trên bản sao chưa đột biến.
- Bảng Phòng nghiên cứu và bảng trang chủ in cùng một con số cho cùng một ô, trên sổ công bằng lẫn sổ cài sẵn.
- Chạy riêng từng tệp trong 277 tệp kiểm, mỗi tệp một tiến trình: mọi tệp xanh. Trước đó `test_repo_layout.py` và
  `test_vietlott_update_summary.py` đỏ khi chạy một mình, vì dựa vào đường dẫn mà tệp kiểm khác đã thêm vào `sys.path`.
- Tái lập: `scripts/research/audit_multi_hit_vip.py --printed` (khoảng 27 giây), `scripts/research/benchmark_table_estimates.py`
  và cùng lệnh với `--repeat 0.3` (dưới 10 giây).
