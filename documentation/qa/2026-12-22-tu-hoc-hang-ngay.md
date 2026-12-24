# Kiểm chứng bộ tự học hằng ngày — 22-12-2026

Thiết kế: [`architecture/2026-12-22-tu-hoc-hang-ngay.md`](../architecture/2026-12-22-tu-hoc-hang-ngay.md).

## 1. Kết quả trên sổ thật

Sổ tới kỳ 22-12-2026: 4 304 kỳ, 116 208 con LOTO. Bộ học chạy khoảng 15 giây.

| | Đặc Biệt | LOTO |
| --- | --- | --- |
| Căn cứ đã rõ là hơn kém chọn bừa dưới 5% | 0/27 | 35/35 |
| Sai số trung vị của một căn cứ, 01-2017 → 12-2026 | ±26,8% → ±9,7% | ±4,5% → ±1,6% |
| Giả thuyết ghép tự ghi nhận | 42 | 78 |
| … không giữ được hiệu ứng ở kỳ sau | 30 | 64 |
| … đang kiểm | 6 | 10 |
| … còn dấu hiệu (may rủi cho khoảng 1,1 và 2,0) | 6 | 4 |
| Hiệu ứng đẹp còn giữ sau một năm (10 đợt) | 1% (z +0,04 ± 0,07) | 6% (z +0,09 ± 0,09) |
| Dự báo trộn so với dự báo đều, 3 939 kỳ đi tiến | −0,63 nat (z −1,02) | +10,54 nat (z +2,07) |
| 10 số đứng đầu, 365 kỳ gần nhất | 37 lần, chọn bừa 36,5 | 880 lần, chọn bừa 869,0 |
| Bằng chứng trên kỳ mới | 0 kỳ | 0 kỳ |

Đọc bảng này:

- **Không căn cứ quen thuộc nào giúp chọn LOTO tốt hơn chọn bừa quá 5%.** Vắng lâu, về nhiều, lô rơi, số lộn, bóng, chạm Đặc
  Biệt, cầu vị trí đều vậy. Với Đặc Biệt, mỗi kỳ chỉ có một con nên cần thêm khoảng 30 năm mới nói được như thế.
- **Một căn cứ đáng theo dõi**: «đuôi về nhiều trong 30 kỳ» (24,20% so với 23,77%, z +3,99). Nó trùng với đợt lệch lồng đơn vị
  20-04 → 24-11-2024 đã xác nhận từ trước ([`research/2026-11-23-dai-quay-mien-bac.md`](../research/2026-11-23-dai-quay-mien-bac.md)).
  Phần lời của dự báo LOTO cũng nằm ở đó: riêng năm 2024 góp +11,08 trong +10,54 nat.
- **Kết quả đẹp trên quá khứ gần như không mang theo gì sang kỳ sau.** Đây là bài học đo được, không phải lời khuyên.

**Sáu giả thuyết Đặc Biệt còn dấu hiệu là nhiều hơn may rủi, nhưng chưa phải bằng chứng.** Trong 300 lịch sử công bằng giả lập
(mục 2), 5 lịch sử (1,7%) cũng có từ sáu trở lên; với LOTO, 54 lịch sử (18%) có từ bốn trở lên. Ba trong sáu giả thuyết dùng
chung vế «số về LOTO nhiều trong 30 kỳ» nên không phải ba phát hiện độc lập. Ba cái còn lại là một căn cứ xét riêng một thứ
trong tuần. z ở các kỳ sau ngày ghi nhận từ 2,08 tới 2,72, và dự báo trộn không được lợi gì từ chúng (−0,63 nat). Bộ học giữ
cả sáu trong diện kiểm với ngưỡng đã đặt trước; trang ghi đúng như thế.

## 2. Phép kiểm trên lịch sử giả lập

`scripts/research/benchmark_self_study.py` dựng lịch sử quay công bằng và lịch sử có cài tín hiệu, rồi cho bộ học chạy nguyên
xi. Khởi động ở kỳ 730.

**Lịch sử công bằng**: 300 lịch sử, mỗi lịch sử 4 304 kỳ. Không có gì để học, nên mọi lời «có bằng chứng» đều là báo nhầm.

| | Đặc Biệt | LOTO |
| --- | --- | --- |
| Lịch sử báo nhầm «có bằng chứng» (căn cứ hoặc giả thuyết) | 0/300 | 0/300 |
| Lịch sử báo nhầm «đủ điều kiện xét dùng» | 0/300 | 0/300 |
| Giả thuyết tự ghi nhận, trung bình (ít nhất – nhiều nhất) | 49,7 (30–84) | 81,3 (50–122) |
| … còn dấu hiệu, trung bình (may rủi dự tính) | 1,32 (1,24) | 2,10 (2,03) |
| Lịch sử có một căn cứ bị gắn «theo dõi» | 11/300 | 14/300 |
| Khoảng 95% ở kỳ cuối có chứa giá trị thật | 99,91% | 99,85% |
| Hiệu ứng đẹp còn giữ sau một năm, trung bình ± độ lệch chuẩn | 0,2% ± 6,7% | 0,1% ± 6,7% |
| Dự báo trộn so với dự báo đều, trung bình | −0,64 nat | −0,59 nat |
| … lúc thấp nhất trong cả 300 lịch sử (cận chứng minh được) | −0,96 (−2,66) | −0,97 (−2,66) |

Lượt 300 lịch sử chạy trước lần siết ngưỡng cuối cùng. Phép tính số e không đổi và ngưỡng nay cao hơn, nên không báo nhầm ở
ngưỡng cũ thì cũng không báo nhầm ở ngưỡng nay. Lượt đo lại trên đúng mã đã gộp (40 lịch sử) cũng 0 báo nhầm.

**Lịch sử có cài tín hiệu**: ba loại, mỗi loại 100 lịch sử 4 300 kỳ, chạy trên mã đã gộp. Đếm số kỳ sau ngày khởi động tới khi
số e của đúng căn cứ ấy vượt ngưỡng của nó.

| Tín hiệu cài vào | Tỉ lệ về của 10 số đứng đầu | Tìm ra | Trung vị số kỳ | Khoảng 95% chứa giá trị thật |
| --- | --- | --- | --- | --- |
| LOTO: số vừa về kỳ trước dễ về lại | 25,28% (chọn bừa 23,77%) | 100/100 | 512 | 100% |
| LOTO: số vắng lâu dễ về hơn | 25,19% (chọn bừa 23,77%) | 100/100 | 560 | 100% |
| Đặc Biệt: số chạm Đặc Biệt kỳ trước dễ về | 13,75% (chọn bừa 10,00%) | 100/100 | 359 | 100% |

Vậy bộ học tìm ra một lệch cỡ 1,5 điểm phần trăm trong khoảng một năm rưỡi. Lệch nhỏ hơn cần lâu hơn, theo bình phương cỡ lệch.

## 3. Phép kiểm

| Tệp | Số phép | Canh |
| --- | --- | --- |
| `tests/forecast/test_self_study.py` | 113 | 62 căn cứ so với cài đặt ngây thơ đọc từng kỳ; không nhìn trước (đổi một kỳ, mọi điểm trước nó giữ nguyên); tỉ số hợp lý là ván cược công bằng (kỳ vọng đúng bằng 1 khi liệt kê đủ kết cục); ngân sách sai cộng đúng 1%; hỗn hợp trùng tổng trên mọi đường đổi chuyên gia; cận thua dự báo đều; khoảng 95% trùng nghiệm chia đôi; tỉ lệ in ra trùng xác suất của mô hình tính từng kỳ, kể cả khi mô hình rất dốc; khoảng của tỉ lệ phủ cả chỗ đường cong đổi chiều; tín hiệu cài sẵn được tìm ra và xác nhận; giả thuyết chỉ chấm trên kỳ sau; chạy từng tối trùng chạy bù một lần; chạy lại không đổi tệp; đổi luật thì cất sổ cũ và nửa ngân sách; bỏ ngày nghỉ; câu chữ in từ số đo; sổ đã commit theo đúng luật đang đóng băng |
| `tests/pages/test_self_study_page.py` | 21 | Đặc Biệt trước LOTO ở mọi phần; mọi căn cứ và giả thuyết có mặt với đúng số của nó; thứ tự; nhật ký; ô tóm tắt; bằng chứng từng hàng; biểu đồ đúng chiều, nhãn không đè đường; cảnh báo khi sổ không khớp; không có `title`, không có địa chỉ dữ liệu |
| `tests/evaluation/test_model_registry.py` | +1 | mục `xsmb/self_study` luôn chạy bóng, kể cả khi đủ điều kiện; dấu vân tay đổi khi luật đổi |
| `tests/evaluation/test_production_automation.py` | mở rộng | kiểm toán đỏ khi bộ học không theo kịp kỳ mới |
| `tests/pipeline/test_rerun_stable_order.py` | mở rộng | bộ học chạy trước sổ đăng ký mô hình, trang dựng sau nó |
| `tests/forecast/test_cage_bayes.py` | +1 | chạy lại trên cùng dữ liệu báo đúng tổng đã ghi trong sổ |
| `tests/frontend/search.test.mjs` | mở rộng | tìm «tu hoc» ra trang mới |

Đột biến: 134 bản sửa sai có chủ ý, mỗi bản đổi đúng một điều mà phép kiểm đặt tên. Bộ học 84/84 bị bắt (lượt đầu có ba bản sống
sót chỉ ra phép kiểm quá lỏng, đã siết), trang 42/42, chỗ nối với sổ đăng ký, kiểm toán và pipeline 8/8.

## 4. Lỗi tìm thấy khi làm

- **Số e của `cage_bayes` lệch ở chữ số thứ mười khi chạy lại.** `prospective` cộng dồn từ giá trị trong bộ nhớ còn sổ ghi chín
  chữ số, nên lượt chạy lại (chỉ đọc sổ) ra 0,0320145745 thay vì 0,0320145743. Nay cả hai đọc tổng từ dòng cuối của sổ.
- **Nhãn cuối đường đè lên đỉnh 2024** của biểu đồ điểm cộng dồn trên điện thoại. `label_side` đếm số điểm nằm dưới từng vị trí
  nhãn rồi chọn phía thoáng hơn.
- **Tỉ lệ về của 10 số đứng đầu tính gần đúng** (24-12-2026, bot đọc PR phát hiện sau khi gộp). Bản đầu đổi θ bằng
  `0,01·exp(θ × điểm trung bình của mười số)`: nó bỏ mẫu số của mô hình `q ∝ exp(θ·z)` và lấy trung bình trước khi mũ hoá. Nay
  mỗi kỳ lấy đúng xác suất mô hình gán cho mười số ấy rồi mới lấy trung bình. So trên 62 căn cứ, LOTO lệch tối đa 0,05% giá trị,
  Đặc Biệt tối đa 1,2%: đầu trên của khoảng 95% của «số trùng ngày, tháng của kỳ tới» từ 11,17% thành 11,29%. Không căn cứ nào
  đổi trạng thái; số e và sổ đăng ký giữ nguyên từng byte. Cột sai số của các dòng nhật ký tới 23-12-2026 giữ số đã ghi.
- **Khoảng 95% của tỉ lệ chỉ lấy ở hai đầu mút của θ** (24-12-2026, cùng lượt đọc PR). Với LOTO, tỉ lệ có thể tăng rồi giảm bên
  trong khoảng: khi chỉ một số có điểm cao, θ = 0,1 và 0,5 cho 26,3% và 19,2%, còn θ = 0,3 cho 28,2%. Nay khoảng lấy cả các điểm
  đổi chiều. Trên sổ thật không số nào đổi (0/19 344 cặp căn cứ và mốc), vì θ thật chưa vượt 0,25.

## 5. Trình duyệt

Chromium, 1 280 và 390 px, nền sáng và nền tối: trang không tràn ngang, không chữ nào trong biểu đồ bị cắt, không lỗi console.
Trên điện thoại, bảng rộng cuộn trong khung riêng của nó.

## 6. Tích hợp

- Menu: Dự báo › Mô hình AI/ML › «Tự học hằng ngày». `refresh_navigation.py` bọc lại mọi trang; `site_assets.py --check` xanh.
- Pipeline: `forecast/self_study.py` sau `special_methods`, trước `model_registry`; `build_self_study` sau
  `build_special_methods`.
- `production_audit`: tệp số đo là tệp bắt buộc và là một bộ học phải theo kịp kỳ mới.

## 7. Giới hạn

- Bộ học không làm tăng xác suất trúng. Nó làm rõ dần điều gì đúng, điều gì không, và sẽ báo khi có bằng chứng thật.
- Danh sách 62 căn cứ do người viết chọn. Bộ học tự ghép chúng, nhưng không tự nghĩ ra loại căn cứ mới.
- Bằng chứng trên kỳ mới bắt đầu từ kỳ 23-12-2026, nên vài trăm kỳ đầu gần như chắc chắn chưa kết luận được gì.
