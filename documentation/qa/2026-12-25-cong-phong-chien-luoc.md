# Phòng chiến lược ghi «ĐẠT» cho hai chiến lược Đặc Biệt ngang chọn bừa — 25-12-2026

Tìm thấy khi đọc lại trang thật sau [đợt sửa Lô VIP cùng ngày](2026-12-25-do-tin-lo-vip.md). Bảng «Phòng chiến lược · Đặc Biệt»
của trang Phòng nghiên cứu ghi «ĐẠT» cho «Đồng thuận vị trí đuôi–đuôi» và «Đồng thuận vị trí đầu–đuôi»; `DASHBOARD.md` ghi «Qua cổng
nghiên cứu» cho đúng hai dòng ấy. Đếm trên cả sổ thì cả hai ngang chọn bừa.

## Số đo

Mỗi chiến lược chọn ba số mỗi kỳ. Mức chọn bừa và p tính chính xác cho kỳ quay công bằng:

| Khoảng | Số kỳ | Đuôi–đuôi: trúng / chọn bừa | p | Đầu–đuôi: trúng / chọn bừa | p |
| --- | ---: | ---: | ---: | ---: | ---: |
| 75% kỳ đầu (07-2015 → 18-02-2024) | 3 093 | 98 / 92,8 | 0,31 | 93 / 92,8 | 0,51 |
| 25% kỳ cuối (từ 19-02-2024) | 1 032 | 49 / 31,0 | 0,0014 | 47 / 31,0 | 0,0038 |
| Cả sổ | 4 125 | 147 / 123,8 | 0,021 | 140 / 123,8 | 0,077 |

Hiệu chỉnh cho 20 chiến lược của bảng thì q nhỏ nhất trên cả sổ là 0,26 ở Đặc Biệt và 0,24 ở LOTO.

## Vì sao cổng cũ sai

Cổng cũ chỉ xét 25% kỳ cuối, với q ≤ 0,05. Cách chia ấy đúng cho một mô hình học trên phần đầu rồi thi ở phần sau. Hai mươi
chiến lược ở đây là luật cố định, không học gì từ sổ, nên cả sổ đều là bài thi. Cắt lấy 25% cuối chỉ là chọn một khoảng tuỳ ý. Khoảng
ấy còn trượt theo ngày và được xét lại mỗi tối, nên sớm muộn cũng có tối một luật vô ích trông như có tác dụng.

**Trên sổ thật**, xét lại cổng cũ ở từng ngày từ 01-03-2019 tới 24-12-2026: 536 trên 2 806 ngày có ít nhất một chiến lược «đạt».
Chín chiến lược từng «đạt», và từ kỳ kế tiếp trở đi không chiến lược nào khác chọn bừa:

| Chiến lược | «Đạt» lần đầu | Số ngày «đạt» | Từ kỳ sau đó: trúng / chọn bừa | p |
| --- | --- | ---: | ---: | ---: |
| Lô rơi | 23-01-2020 | 6 | 601 / 589,1 | 0,29 |
| Dàn đầu Đặc Biệt | 13-08-2020 | 299 | 236 / 230,0 | 0,35 |
| 5 số nóng nhất trong 90 ngày | 25-08-2020 | 171 | 132 / 114,4 | 0,053 |
| Chạm đầu Đặc Biệt | 05-09-2020 | 281 | 444 / 432,6 | 0,28 |
| Ghép Đặc Biệt × Giải nhất | 24-10-2020 | 10 | 41 / 42,2 | 0,59 |
| Bộ Đặc Biệt | 27-11-2020 | 90 | 154 / 158,1 | 0,65 |
| Lô lộn | 25-12-2025 | 133 | 95 / 85,7 | 0,14 |
| Đồng thuận vị trí đuôi–đuôi | 13-09-2026 | 103 | 6 / 3,1 | 0,087 |
| Đồng thuận vị trí đầu–đuôi | 13-09-2026 | 103 | 6 / 3,1 | 0,087 |

p nhỏ nhất sau hiệu chỉnh Holm cho chín dòng là 0,48.

**Trên 300 sổ quay công bằng** (mỗi sổ 4 306 kỳ, xét mỗi ngày trong 365 ngày cuối, chế độ Đặc Biệt):

| Cổng | Có luật «đạt» ở ngày cuối | Có luật «đạt» ít nhất một ngày trong năm |
| --- | ---: | ---: |
| Cũ: 25% kỳ cuối, q ≤ 0,05 | 4,3% số sổ | 16,7% số sổ |
| Cả sổ, q ≤ 0,05 | 4,3% | 8,0% |
| Mới: cả sổ, q ≤ 0,01 | 1,0% | 1,3% |

## Sửa

- `research.strategy_lab.gate` xét cả sổ: q ≤ 0,01 (BH trên 20 chiến lược của bảng), độ nâng ≥ 1,03, hiệu ứng tối thiểu như cũ, và
  phần tư kỳ cuối cũng phải hơn chọn bừa. Không chiến lược nào qua, ở cả hai bảng.
- p là đuôi chính xác của số lần trúng khi quay công bằng (`fair_tail`): mỗi kỳ có đúng cỡ dàn của nó, LOTO tính đúng 27 lần rút
  trùng nhau. Trước đó p là xấp xỉ chuẩn trên mức nền ước lượng từ phần đầu của sổ.
- Trang và `DASHBOARD.md` in số lần trúng cạnh số lần chọn bừa, p và q của cả sổ. Độ nâng của 25% kỳ cuối vẫn in, kèm câu nói rõ nó
  chỉ để tham khảo. Câu kết luận trên trang in từ bảng số.
- Tệp số liệu của cổng cũ không còn được đọc: trang ghi «Chưa có dữ liệu» thay vì in kết luận cũ.

Bảng «Tỷ suất xuất hiện theo gan» của `DASHBOARD.md` cũng được sửa. Dòng gan 0 in «0.00%» cho 0 lần quan sát, và cột ý nghĩa lặp một câu
ở mọi dòng. Nay bảng bỏ mức gan chưa có lần quan sát nào, in mức nền cạnh từng tỉ lệ (cột `baseline_rate` do `stats.hazard_stats` ghi)
và ghi dòng nào lệch quá ba sai số chuẩn. Hiện không dòng nào lệch.

## Đã xem và giữ nguyên

Ba bảng khác của trang có cổng riêng: tường lửa nghiên cứu, họ vị trí chéo độ trễ và cầu bóng. Chúng dò hàng nghìn đường cầu rồi kiểm FDR trên
phần huấn luyện, nên phần giữ lại chỉ dùng để xác nhận. Hiện không đường nào qua. Cổng thì đúng, nhưng bảng vị trí chéo lại xếp hạng theo tập
giữ lại; lỗi ấy được [sửa riêng cùng ngày](2026-12-25-bang-xep-theo-tap-giu-lai.md).

`fair_tail` coi cỡ dàn là cho trước. Bốn luật («Lô rơi», «Lô lộn», «Bộ Đặc Biệt», «Ghép Đặc Biệt × Giải nhất») có cỡ dàn đổi theo kỳ trước nên
đã đo riêng trên 4 125 kỳ công bằng. Với «Bộ» và «Ghép», tính chính xác cả hai cách: chênh lớn nhất ở mọi ngưỡng là 0,05% (ví dụ «Bộ» ở bảng Đặc
Biệt có p ≤ 0,01 với xác suất 0,9265%, cách tính của `fair_tail` cho 0,9266%). Với «Lô rơi» và «Lô lộn» ở bảng LOTO, mô phỏng 240 000 sổ cho p ≤ 0,01 ở
1,015% ± 0,020% số sổ. Sai khác ấy không đổi kết luận nào.

## Kiểm chứng

- `fair_tail` trùng phân phối nhị thức khi cỡ dàn không đổi, trùng phép nhân chập trực tiếp khi cỡ dàn đổi theo kỳ, và trùng công
  thức bao hàm – loại trừ tính bằng số nguyên cho 27 giải.
- Chạy nguyên phòng chiến lược trên 120 sổ quay công bằng khác, mỗi chế độ 2 400 giá trị p: p ≤ 0,05 ở 4,8% (LOTO) và 4,5% (Đặc Biệt), p ≤ 0,01
  ở 1,2% và 1,0%. Có chiến lược «đạt» ở ngày cuối: 0/120 sổ ở LOTO, 2/120 sổ ở Đặc Biệt.
- `tests/research/test_strategy_lab_gate.py` cài sẵn ba sổ: luật chỉ đẹp ở phần tư cuối (phải trượt), luật đúng suốt sổ (phải qua), luật
  đã hết tác dụng (phải trượt).
- Đột biến: 36/36 làm phép kiểm đỏ; bản chưa đột biến xanh.
- Bảng 300 sổ và bảng chín chiến lược tái lập bằng `scripts/research/benchmark_strategy_gate.py`, khoảng 5 phút trên bốn lõi.
