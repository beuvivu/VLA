# Rà soát việc phán đoán Đặc Biệt và máy dò quy luật — 25-12-2026

Yêu cầu của chủ dự án ngày 24-12-2026: «Hiện không phán đoán được đề chuẩn, hãy xem xét lại».

Số liệu: 4 306 kỳ trong sổ chuẩn, từ 01-01-2015 đến 24-12-2026. «Trúng» nghĩa là đúng hai số cuối giải Đặc Biệt.

## Trả lời ngắn

- **Mọi danh sách Đặc Biệt đang công bố trúng ngang chọn bừa.** Không danh sách nào hơn hay kém một cách rõ ràng.
- **Chưa tìm thấy quy luật nào.** Đã thử hơn 340 triệu cách lấy số từ các kỳ trước, cộng lịch, chu kỳ, kỳ giống nhau, học
  máy và kết quả hai miền kia. Không cách nào giúp chọn trúng hơn chọn bừa.
- **Hệ thống có hai lỗi thật.** Chuỗi tính đang chạy gần như không nhận ra một quy luật thật nếu nó xuất hiện (mục 3). Hai
  trong ba tác tử in xác suất Đặc Biệt cao hơn thực tế (mục 6).
- **Cách khắc phục là một máy dò mới.** Mỗi tối nó xét lại 48,8 triệu quy luật trên cả sổ. Nếu kỳ quay có quy luật đủ mạnh,
  nó gọi đúng tên quy luật và con số cho kỳ tới. Hiện nó trả lời: chưa có.

Khi kỳ quay công bằng, một dàn N số trúng N% số kỳ, dù chọn những số nào. Không phép tính nào thay đổi được điều ấy; phép
tính chỉ giúp nhận ra lúc kỳ quay thôi công bằng.

## 1. Thành tích thật

65 kỳ có sổ phỏng đoán, 21-10 → 24-12-2026. Danh sách được khoá trước giờ quay rồi mới chấm.

| Danh sách | Số mục trúng | Chọn bừa kỳ vọng |
| --- | ---: | ---: |
| Tổ hợp, 10 số | 5 | 6,5 |
| Cầu Kèo, 10 số | 4 | 6,5 |
| Học máy, 10 số | 4 | 6,5 |
| Hệ ba tác tử, 5 số | 4 | 3,25 |
| Soi đường ổn định, 10 số | 6 | 6,5 |
| Cầu đẹp nhất | 14 | 12,5 |
| Cầu Đặc Biệt (chạm) | 213 | 226,4 |
| Cầu Đặc Biệt theo thứ | 235 | 225,7 |
| Cầu bộ số | 44 | 43,3 |

Xác suất mà tổ hợp công bố cũng gần như phẳng: kỳ 25-12, cả 100 số nằm trong khoảng 0,990–1,013%. Nó đang nói đúng điều đo được: không số nào
đáng tin hơn số khác.

## 2. Những hướng đã tìm

| Hướng | Đã thử | Kết quả |
| --- | --- | --- |
| Ghép hai vị trí thành số, mọi phép cộng và bóng, 1–60 kỳ trước | 83,1 triệu cầu | Cầu tốt nhất trúng 83 lần; bốn sổ công bằng giả lập cho 82–89. 1 000 cầu tốt nhất của nửa đầu sổ trúng 2,08% ở nửa ấy và 0,996% ở nửa sau |
| Mọi quan hệ giữa hai chữ số kỳ trước và đầu, đuôi, tổng | 258 triệu phép kiểm | Độ lệch lớn nhất 18,72; riêng may rủi đã cho khoảng 19,87 |
| Một vị trí kỳ trước với đầu, đuôi, tổng, chạm | 25 680 bảng | p nhỏ nhất 7,4·10⁻⁶, không còn ý nghĩa khi tính số bảng đã thử |
| Giải khác trong cùng tối | 408 bảng | Không bảng nào nổi bật |
| Số nào về nhiều hơn | 100 số | Đều (p 0,85) |
| Thứ, ngày, tháng, số trùng ngày | 142 phép kiểm | p sau hiệu chỉnh 0,87 và 0,14 |
| Chu kỳ, lặp lại sau 1–3 000 kỳ | 216 561 tần số | p 0,023 và 0,077, không đủ khi kể cả các hướng khác |
| Tìm kỳ giống kỳ vừa quay | 64 cách đo | z lớn nhất 2,11 |
| Học máy trên 107 chữ số của kỳ trước | 2 303 kỳ đi tiến | 10 số đứng đầu trúng 9,7–10,4% |
| Kết quả miền Nam, miền Trung cùng ngày | mọi đài | z −1,02 |

Các phép tìm này chạy một lần trong phiên 24 → 25-12-2026 bằng kịch bản tạm, không nằm trong kho. Phần tái lập được là máy
dò ở mục 4.

## 3. Chuỗi đang chạy bỏ sót quy luật thật

Cách kiểm: chép sổ, cài một quy luật vào Đặc Biệt, chạy đúng chuỗi tính của pipeline trên bản chép, rồi xem con số đúng của
kỳ tới được bao nhiêu phần trăm. Hai cột cuối lấy từ cùng một bản chép.

| Quy luật cài vào | Trúng thật | Chuỗi đang chạy cho đáp án | Máy dò cho đáp án |
| --- | ---: | ---: | ---: |
| Cầu G3.4 ghép G6.3, cả sổ | 483/4 305 | 1,007%, hạng 1 | 10,0%, hạng 1 |
| Cùng cầu ấy, yếu hơn | 284/4 305 | **1,000%, hạng 34** | 5,0%, hạng 1 |
| Yếu hơn nữa | 185/4 305 | 1,004%, hạng 2 | 5,0%, hạng 1 |
| Yếu nhất | 140/4 305 | 1,005%, hạng 1 | 2,5%, hạng 1 |
| Cầu mới chạy 150 kỳ cuối | 32/206 | **0,999%, hạng 36** | 11,2%, hạng 1 |
| Số 37 về nhiều | 214/4 206 | 1,533%, hạng 1 | 5,0%, hạng 1 |
| Đuôi 7 về nhiều | 827/4 306 | cả đuôi 10,99% | cả đuôi 22,0% |
| Đặc Biệt kỳ trước cộng 1 | 682/4 305 | 1,340%, hạng 1 | 14,4%, hạng 1 |

Một cầu trúng 11% số kỳ mà chuỗi đang chạy vẫn cho đáp án 1,007%. Lý do: phần cầu của nó học một mức co chung cho mọi cầu.
Hàng nghìn cầu không có gì kéo mức chung ấy về nền, nên một cầu thật duy nhất bị kéo theo. Cách co ấy đúng khi mọi cầu na ná
nhau, và sai khi chỉ một cầu là thật.

## 4. Máy dò quy luật

Mã: `src/forecast/special_rules.py`. Kết quả hiện đầu phần Đặc Biệt của trang «Dự đoán kỳ tới».

### Cách tính

Máy dò so hai giả thuyết: kỳ quay công bằng, và một trong 48,8 triệu quy luật là thật. Trước mỗi kỳ, nó cho mỗi số 00–99 một
xác suất, trộn từ mọi quy luật theo sức nặng hiện có của chúng. Khi có kết quả, sức nặng của từng quy luật được cập nhật theo
đúng công thức Bayes, không xấp xỉ. Bằng chứng E thay đổi theo đúng một phép nhân:

`E sau kỳ = E trước kỳ × 100 × (xác suất máy dò đã cho con số vừa về)`

Ba hệ quả:

- **Không bị đánh lừa bởi số lượng.** Kỳ quay công bằng thì E có kỳ vọng 1 mãi mãi, nên khả năng E có lúc vượt 100 không quá
  1%, dù thử 48,8 triệu hay một quy luật. Đây là lỗi mà mọi cách «chọn cầu trúng nhiều nhất» đều mắc.
- **Không thua chọn bừa bao nhiêu.** Phần «công bằng» luôn giữ ít nhất 91,6% sức nặng ban đầu, nên cả sổ máy dò thua dự báo
  đều nhiều nhất 0,088 nat.
- **Bắt được quy luật mới xuất hiện.** Cứ 100 kỳ, 0,2% sức nặng của phần «công bằng» được chia cho mọi quy luật, coi như chúng
  vừa bắt đầu.

### Các quy luật

| Nhóm | Số quy luật | Ví dụ |
| --- | ---: | --- |
| Ghép hai vị trí | 41 559 870 | chữ số 2 của G3.4 ghép bóng dương chữ số 3 của G6.3, cách 2 kỳ |
| Tổng hai vị trí | 6 933 600 | tổng bằng chữ số 1 của G3.1 cộng chữ số 2 của G5.2 cộng 3 |
| Số cuối của một giải | 162 000 | hai số cuối G5.3 đảo lại |
| Một vị trí | 141 240 | đuôi bằng chữ số 4 của G2.1 |
| Số, đầu, đuôi, tổng, chạm về nhiều | 1 120 | luôn chọn đầu 6 vào Thứ Bảy |

Bốn nhóm đầu đọc từ 1 đến 30 kỳ trước. Mỗi nhóm nhận 1/5 sức nặng; trong nhóm, quy luật đơn giản và kỳ gần nhận nhiều hơn.
Mỗi quy luật được thử với ba hoặc bốn mức trúng, có cả mức thấp hơn chọn bừa cho trường hợp «ít về».

### Khi nào nói gì

| Trạng thái | Điều kiện |
| --- | --- |
| Chưa có | bằng chứng trên cả sổ dưới 100 |
| Có dấu hiệu | bằng chứng trên cả sổ từ 100 |
| Có quy luật | riêng các kỳ sau 25-12-2026 cho bằng chứng từ 100, và nhật ký khớp với phép tính lại |

Ngày mốc là 25-12-2026 vì các mức trúng và sức nặng được đặt khi đã xem sổ tới 24-12. Kỳ đầu tiên được tính là kỳ 26-12.

### Số đo trên sổ thật

- Bằng chứng: **0,94**. Mức cao nhất từ đầu sổ: 1,007.
- Khả năng đang có một quy luật nào đó: 2,6%. Trước khi xem kết quả, giả định ban đầu là 8,4%.
- Quy luật mạnh nhất: đuôi Đặc Biệt trùng chữ số 4 của G2.1 kỳ trước, 58/1 006 kỳ so với 100,6 kỳ vọng, tức ít về hơn. Khả
  năng nó là thật: 0,74%.
- 10 số đứng đầu cộng lại 10,01%.

## 5. Kiểm chứng

- **Đẳng thức.** Bằng chứng sau kỳ kế tiếp khớp 100 lần xác suất đã cho, ở 21 trường hợp quanh ranh giới đoạn 100 kỳ. Sai lệch
  lớn nhất 2·10⁻¹⁶.
- **Tính lại độc lập.** Sức nặng của từng quy luật đứng đầu bằng phép đếm từng kỳ một.
- **Quy luật cài sẵn.** 8/8 bản được tìm ra đúng quy luật, đúng con số, bằng chứng từ 10¹⁵ trở lên.
- **Sổ công bằng giả lập.** 4/4 bản không báo gì. Bằng chứng cao nhất là 1,04.
- **Mức nhìn thấy được.** Với xác suất 90%, máy dò phát hiện một cầu ghép hai vị trí trúng đều 2,6% trên cả sổ, 8,7% trong 365
  kỳ, hoặc 20% trong 100 kỳ.
- **Phép kiểm.** `tests/forecast/test_special_rules.py`, `tests/pages/test_next_draw_page.py`. 42 đột biến đều làm phép kiểm đỏ.

Tái lập: `scripts/research/benchmark_special_rules.py`, khoảng 13 giây cho mỗi bản sổ.

## 6. Giới hạn và việc còn lại

- **Cầu yếu vẫn lọt.** Một cầu trúng đều dưới 2,6% lẫn vào may rủi của hàng chục triệu cầu khác. Theo luật trả thưởng của
  [kiểm toán 03-10](2026-10-03-kiem-toan-mo-hinh-xac-suat.md), chọn bừa hoàn 0,70 đồng mỗi đồng, nên phải trúng 1,43% mới hoà
  vốn. Khoảng 1,43–2,6% là vùng sổ 4 306 kỳ chưa phân xử được.
- **Quy luật ngoài năm nhóm** (ví dụ ghép ba vị trí) không được xét. Thêm nhóm thì phải mở bản mới.
- **Máy dò chạy bóng.** Nó không vào tổ hợp và không vào sổ phỏng đoán. Khi trạng thái là «Có quy luật», việc đưa vào là quyết
  định riêng của chủ dự án.
- **Hai tác tử in xác suất cao, đã sửa cùng ngày.** Tác tử tần suất và tác tử Markov cho số đứng đầu trung bình 1,32% và 1,84%
  mà không có kiểm định nào chống lưng. Trên 66 kỳ đã chấm, log-loss của chúng là 4,612 và 4,638; mức nền là 4,605. Cách sửa:
  [độ tin ba tác tử](../qa/2026-12-25-do-tin-ba-tac-tu.md).
