# Hai tác tử in xác suất cao hơn thực tế — 25-12-2026

Phát hiện khi rà lại việc phán đoán Đặc Biệt ([ghi chú rà soát](../research/2026-12-25-ra-soat-dac-biet.md), mục 6).

## Lỗi

Hệ ba tác tử có ba bộ dự báo: tần suất, Markov và mạng. Từ 20-10-2026 chỉ mạng phải chứng minh kỹ năng trước khi được tin.
Hai bộ kia phát thẳng con số thô.

| Số Đặc Biệt đứng đầu, 67 kỳ của bản 2 | Trung bình | Cao nhất | Thật ra |
| --- | ---: | ---: | ---: |
| Tác tử tần suất | 1,32% | 2,62% | 1% |
| Tác tử Markov | 1,84% | 2,48% | 1% |
| Hỗn hợp ứng viên của cả hệ | 1,20% | 1,59% | 1% |

Hệ này chạy bóng, nên lỗi không chạm xác suất công bố hay tổ hợp. Nhưng người xem vẫn thấy nó: cột «ứng viên» trên trang Độ tin
cậy, và danh sách «Hệ ba tác tử» trên trang Live. Kỳ 25-12-2026, năm số Đặc Biệt của danh sách ấy in 1,16–1,30%; mọi danh sách
Đặc Biệt khác có in xác suất đều nằm trong khoảng 1,00–1,01%.

## Con số thô có kỹ năng không

Không. Đi tiến 3 000 kỳ, cả hai tác tử kém mức nền ở cả hai chế độ:

| Tác tử | Chế độ | Hơn nền (nat mỗi kỳ) | z | Độ tin > 0 khi thẩm định 30 kỳ | 365 kỳ |
| --- | --- | ---: | ---: | ---: | ---: |
| Tần suất | Đặc Biệt | −0,006824 | −3,46 | 14,3% số kỳ | 0,0% |
| Markov | Đặc Biệt | −0,018820 | −5,22 | 24,5% | 1,8% |
| Tần suất | LOTO | −0,000059 | −2,25 | 30,0% | 21,9% |
| Markov | LOTO | −0,000093 | −3,94 | 35,1% | 6,4% |

## Sửa

- **Cùng một luật cho cả ba.** Mỗi tác tử phát `độ tin × số thô + (1 − độ tin) × mức nền`, độ tin = `model_trust(s)` =
  clip(20·s, 0, 1), s là kỹ năng thẩm định so với mức nền.
- **Hai tác tử tần suất và Markov thẩm định trên 365 kỳ gần nhất.** Mỗi kỳ được chấm bằng dự báo tính từ các kỳ trước nó. Với
  30 kỳ, may rủi thôi đã đủ cho độ tin dương ở 14–35% số kỳ. Dưới 60 kỳ thẩm định thì độ tin bằng 0.
- **Cách tính số thô không đổi.** Mã mới đi một lượt qua sổ (0,3 giây) thay cho tính lại từng kỳ. Nó trùng từng bit với mã cũ ở
  10 độ dài sổ mỗi chế độ, kể cả ngay sau kỳ nghỉ Tết.
- **Năm số của hệ do ba tác tử tự xếp.** Chúng xếp theo phần đóng góp của ba tác tử, hoà thì theo điểm thô, như danh sách ML.
  Xếp theo hỗn hợp ứng viên thì khi mọi độ tin bằng 0, năm số ấy là bản sao của tổ hợp đang công bố, và trang Live hiện một
  nguồn thành hai. Lời giải thích của mỗi số in cả điểm thô lẫn độ tin.
- **Bản mới, sổ mới.** `AGENT_POLICY` = 3, họ sổ `xsmb_three_agents_v3`. Sổ bản 2 được cất nguyên thành
  `agents_<chế độ>.xsmb_three_agents_v2.json`, không chấm lại. Trang chỉ tóm tắt sổ cũ khi mã kiểm của tệp còn khớp.
- **Trang Độ tin cậy** in độ tin của từng tác tử, kỳ bắt đầu của bản hiện tại và kết quả các bản cũ.

Kỳ 25-12-2026: cả hai tác tử có độ tin 0 ở cả hai chế độ. Xác suất ứng viên cao nhất của Đặc Biệt là 1,003%, trước khi sửa là
1,296%.

## Kiểm chứng

- `tests/forecast/test_xsmb_agents.py`: đường đi một lượt được so với cách tính thẳng từ định nghĩa ở 12 độ dài sổ; tín hiệu
  cài sẵn phải nhận đúng độ tin của luật; sổ không có kỹ năng phải ra đúng mức nền.
- 43 đột biến trên mã tác tử, sổ và trang đều làm phép kiểm đỏ, và 2 đột biến trên máy dò quy luật.
- `tests/forecast/test_special_rules.py` có thêm trường hợp mốc đối chiếu trùng ranh giới đoạn: bằng chứng đọc lại ở mốc 100, 300,
  1 000 và 4 300 kỳ của sổ thật trùng với lần quét dừng đúng ở đó (lệch không quá 10⁻¹⁶).
- Bảng trên tái lập bằng `scripts/research/benchmark_agent_trust.py`, khoảng 8 giây.

## Giới hạn

- Luật tin rất thận trọng. Khi cài vào sổ một số về 5% số kỳ, tác tử Markov xếp nó hạng 1 nhưng chỉ cho 1,11%. Việc nhận ra
  và gọi đúng xác suất của một quy luật thật là phần của máy dò quy luật (`forecast.special_rules`).
- Mạng vẫn thẩm định trên 30 kỳ, vì mỗi kỳ thêm là một lần huấn luyện lại. May rủi có thể cho nó độ tin nhỏ: 0,5% ở kỳ
  25-12-2026. Trong 67 kỳ của bản 2, số đứng đầu của nó chưa vượt 1,02%.
