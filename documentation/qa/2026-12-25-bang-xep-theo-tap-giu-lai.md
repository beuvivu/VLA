# Bảng vị trí chéo xếp hạng theo chính con số may nhất — 25-12-2026

Tìm thấy khi đọc lại trang Phòng nghiên cứu sau [đợt sửa Phòng chiến lược cùng ngày](2026-12-25-cong-phong-chien-luoc.md). Bảng
«Họ vị trí chéo độ trễ» xếp 5 832 quy tắc theo độ nâng ở tập giữ lại, rồi in đúng con số ấy. Tập giữ lại sinh ra để kiểm quy tắc đã
chọn ở phần trước. Dùng nó để xếp hạng thì dòng đầu bảng chỉ là quy tắc may nhất trong 5 832.

## Số đo

Độ nâng 1,00 là bằng chọn bừa. Cột cuối là 160 sổ quay công bằng dài 4 306 kỳ, chạy qua đúng phòng nghiên cứu này:

| Bảng | Cột | Sổ thật | Sổ công bằng: 95% nằm trong |
| --- | --- | ---: | ---: |
| Cũ: xếp theo tập giữ lại | Dòng đầu, giữ lại | 1,43 | 1,29 – 1,45 |
| Cũ: xếp theo tập giữ lại | Trung bình 10 dòng, giữ lại | 1,32 | 1,26 – 1,33 |
| Mới: xếp theo p huấn luyện | Trung bình 10 dòng, huấn luyện | 1,14 | 1,07 – 1,15 |
| Mới: xếp theo p huấn luyện | Trung bình 10 dòng, kiểm định | 1,03 | 0,96 – 1,05 |
| Mới: xếp theo p huấn luyện | Trung bình 10 dòng, giữ lại | 1,01 | 0,95 – 1,03 |

Dòng đầu bảng cũ (tổng của giải bảy 3 và giải năm 5, đoán đuôi Đặc Biệt) có độ nâng 1,43 ở tập giữ lại, 1,02 ở huấn luyện và 0,90 ở
kiểm định. Không quy tắc nào qua FDR 5% ở huấn luyện, và không quy tắc nào qua cổng.

## Phần còn hơn nền đến từ đâu

100 quy tắc đẹp nhất ở huấn luyện còn 1,023 ở kiểm định và 1,017 ở giữ lại. Mỗi con số ấy chỉ 1 trong 160 sổ công bằng đạt tới, nên
đã đo riêng:

- Chọn lại đầu mỗi năm rồi chấm năm sau (2017–2026, đã bỏ quy tắc trùng): nhóm Đặc Biệt không giữ được gì (z từ −0,3 đến 0,6). 100
  quy tắc LOTO đứng đầu giữ khoảng 0,7% (z = 2,25).
- Không cần chọn quy tắc nào: trung bình của mọi quy tắc LOTO cũng hơn nền (z = 2,8). Vậy phần hơn ấy không thuộc về cầu nào.
- Dấu vết rõ nhất là chữ số hàng đơn vị lặp lại giữa các kỳ: tích giữa 30 kỳ trước và kỳ này có z = 4,5 trên cả sổ, còn 2,8 khi bỏ
  đợt lệch lồng 20-04 → 24-11-2024 mà kho đã xác nhận. Lấy ô lớn nhất trong 24 phép đo cùng loại thì không sổ nào của 400 sổ công bằng
  tới 4,5.

Đợt lệch lồng ấy là thứ `forecast.cage_bayes` đang theo dõi, với phép kiểm tiến cứu đăng ký từ 23-11-2026. Nó vẫn chạy bóng: hơn 0,7%
nghĩa là 23,9% thay cho 23,8%. Phần còn lại sau khi bỏ đợt ấy nhỏ, được tìm thấy khi đã nhìn dữ liệu, nên chưa đủ để kết luận.

## Sửa

- `research.crosslag_positional_lab.LAB_ORDER` xếp quy tắc qua cổng trước, rồi theo p huấn luyện. Bản cắt mà git theo dõi còn 100 dòng.
- Trang in độ nâng ở cả ba tập, q, cổng, và mỗi phép đoán LOTO hay Đặc Biệt. Hai quy tắc chỉ đổi chỗ A và B mà cho cùng kết quả thì in
  một dòng: ba trong mười dòng của bảng cũ là bản soi gương. Câu dưới tiêu đề in từ số đo.
- `DASHBOARD.md` có hai bảng cùng kiểu, «Đồng xuất hiện Phi». Bảng Đặc Biệt vô nghĩa: mỗi kỳ chỉ có một giải Đặc Biệt nên hai số không
  bao giờ cùng về, và nó chỉ xếp các số ít về nhất. Bảng LOTO in cặp mạnh nhất trong 4 950 cặp mà không nói cặp may nhất của một sổ
  công bằng mạnh cỡ nào. Cả hai được thay bằng «Cặp LOTO cùng về nhiều nhất»: 12–68 cùng về 298 kỳ, còn cặp đứng đầu của một sổ công bằng
  dài như thế cùng về 286–302 kỳ (90% số sổ).
- `core.xsmb_domain.pair_chance_maximum` tính bằng numpy, không gọi scipy nữa, để `DASHBOARD.md` dùng chung một phép tính với trang chủ
  và trang Tần suất cặp. Kết quả trùng bản cũ trên 2 057 độ dài sổ từ 1 tới 12 000 kỳ.

## Đã xem và giữ nguyên

Các bảng xếp hạng khác của kho đã in sẵn thứ cần để đọc đúng: «Cầu bóng» xếp theo huấn luyện và in cả ba tập; các bảng «A → B», «mức ý
nghĩa» và «theo thứ» in p hoặc q; bảng cặp số trên trang in cặp may nhất của kỳ quay công bằng; bảng gan và tần suất là số đếm.
Tệp `cooccurrence_phi_*.csv` vẫn được ghi: con số đúng, chỉ cách trình bày sai.

## Kiểm chứng

- Phép kiểm mới buộc bảng xếp theo p huấn luyện, giữ quy tắc qua cổng ở đầu, bỏ dòng soi gương nhưng không bỏ hai phép ghép khác nhau,
  và câu dưới tiêu đề khớp số trong bảng. `pair_chance_maximum` được so với bảng nhị thức chính xác.
- Đột biến: 29/29 làm phép kiểm đỏ; bản chưa đột biến xanh.
- Mọi số đo ở trên tái lập bằng `scripts/research/benchmark_crosslag_table.py`, khoảng 4 phút trên bốn lõi.
