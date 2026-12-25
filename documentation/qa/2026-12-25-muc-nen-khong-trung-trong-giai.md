# Mức nền LOTO sai một chút vì bỏ qua luật không trùng trong một giải — 25-12-2026

Kho tính mức nền LOTO như thể 27 số của một kỳ được rút độc lập: 1 − 0,99²⁷ = 23,766%. Đối chiếu với sổ thật thì ba sự kiện cùng lệch
gần ba lần sai số: một số có về, hai số cùng về, một số về ≥ 2 nháy. Nguyên nhân là kỳ quay thật không rút độc lập: trong MỘT giải không
bao giờ có hai số trúng trùng nhau.

## Số đo

4 306 kỳ, đếm các cặp số trúng giống hệt nhau trong cùng một giải:

| Giải | Số lần quay | Cặp trùng trong sổ | Kỳ vọng nếu rút độc lập |
| --- | ---: | ---: | ---: |
| Nhì | 2 | 0 | 0,04 |
| Ba | 6 | 0 | 0,65 |
| Tư | 4 | 0 | 2,58 |
| Năm | 6 | 0 | 6,46 |
| Sáu | 3 | 0 | 12,92 |
| Bảy | 4 | 0 | 258,36 |
| Cộng | | 0 | 281,01 |

Luật này rút ra từ sổ. Chưa đối chiếu được với văn bản thể lệ quay thưởng (Điều 27, Thông tư 75/2013/TT-BTC), vì mạng của phiên làm
việc không tới được các trang đăng văn bản ấy.

Bốn số giải bảy khác nhau thì mỗi số dễ có mặt hơn một chút và khó về hai nháy hơn một chút. Số nháy kỳ vọng của một số vẫn là 0,27, và
Đặc Biệt vẫn là 1%. Cột z là độ lệch của sổ thật so với từng luật, sai số tính theo kỳ từ chính sổ:

| Sự kiện trong một kỳ | Rút độc lập | Đúng luật quay | Sổ thật | z so với độc lập | z so với đúng luật |
| --- | ---: | ---: | ---: | ---: | ---: |
| Một số có về | 23,766% | 23,817% | 23,831% | +2,83 | +0,60 |
| Hai số cùng về | 5,488% | 5,512% | 5,519% | +2,85 | +0,64 |
| Một số về ≥ 2 nháy | 2,975% | 2,936% | 2,915% | −2,91 | −1,01 |
| Một số về ≥ 3 nháy | 0,244% | 0,233% | 0,239% | −0,70 | +0,84 |

## Kết luận nào đổi theo

- **Trang Độ tin cậy** in «Đứt gãy cấu trúc: số con khác nhau mỗi kỳ» với p = 0,007. Dấu hiệu ấy do mức nền sai sinh ra. Tính lại theo
  đúng luật thì p = 0,26.
- **Phòng chiến lược**, 20 luật LOTO: mức nền cũ thấp nên luật nào cũng được lợi sẵn 0,2%. p nhỏ nhất 0,040 → 0,062, q nhỏ nhất 0,24 → 0,36.
- **Lô VIP**: mỗi con in 2,94% thay cho 2,97%; kỳ có ít nhất một trong năm con về ≥ 2 nháy là 13,9% thay cho 14,1%.
- **Thành tích qua các kỳ đã quay**: chọn bừa kỳ vọng 2 979,5 mục thay cho 2 975,2; các danh sách trúng 2 997. p 0,73 → 0,78.
- **Trang chủ, Tần suất cặp**: một cặp LOTO cùng về kỳ vọng 237,3 kỳ thay cho 236,3; cặp may nhất của kỳ quay công bằng 294 thay cho 293.
- Mọi xác suất LOTO in ra cao thêm khoảng 0,05 điểm phần trăm, cùng một lượng cho mọi số nên thứ hạng giữ nguyên. Chạy lại cả pipeline
  trên cùng dữ liệu thì không danh sách nào đổi số: sổ phỏng đoán kỳ 25-12 chỉ đổi 142 mức nền và 10 xác suất của hệ ba tác tử.

## Sửa

- `core.xsmb_domain` giữ luật quay một lần: `ENDINGS_LEFT` (số lượng số còn có thể ra trước mỗi lần quay), `absent_rate`,
  `appear_rate` và hàm ngược `appear_share`, `present_law`, `nhay_law`, `repeat_rate`, `PAIR_COOCCURRENCE_RATE`, và bộ mô phỏng
  `fair_endings`. `LOTO_BASELINE_RATE` suy ra từ đó.
- Không module nào của `src/` còn tự viết công thức 27 lần rút độc lập. Kỳ quay công bằng mô phỏng của bảng thành tích, trang Độ tin
  cậy, bộ kiểm ngẫu nhiên và «LOTO theo thứ» đi qua `fair_endings`.
- Trang Live tính mức nền từ chính bố cục giải của nó; trang Tần suất cặp nhận mức nền từ trang nhúng, không viết cứng nữa.
- Sổ đã khoá giữ nguyên `base` đã ghi. Bảng thành tích tính lại mức chọn bừa từ luật trúng của từng mục, nên kỳ cũ và kỳ mới dùng
  cùng một thước.
- Tăng phiên bản ở nơi phép đo đổi: `confidence_matrix.STAT_VERSION` 3 (tính lại 10 000 lịch sử công bằng), `weekday_loto.STAT_VERSION`
  2, `multi_hit_report.MEASURE_VERSION` 12, `algorithms.AGENT_POLICY` 4 (họ `xsmb_three_agents_v4`; sổ v3 được cất nguyên vẹn).

## Đã xem và giữ nguyên

- Bảng [«Họ vị trí chéo độ trễ»](2026-12-25-bang-xep-theo-tap-giu-lai.md) và luật trễ của kho tri thức so với số con về ở chính kỳ được
  chấm, không dùng mức nền này. Kết quả của chúng không đổi.
- `COMPONENT_POLICY` và `online_learning.RECIPE`: các thành phần chỉ dịch 0,2% mức nền, còn đổi phiên bản thì bỏ cả lịch sử học. Mỗi
  dòng sổ của bộ học lưu sẵn xác suất của chính nó.
- Phép kiểm đã đăng ký (đuôi nóng, tổng – bóng – chạm, `self_study`, `special_rules`, `cage_bayes`): không sửa tham số nào. Phép thử trên
  chữ số và phép đếm nháy vẫn đúng: rút không lặp làm số nháy của một số bớt dao động (phương sai thấp hơn 0,5%), nên chúng không báo
  nhầm nhiều hơn mức đã hứa.
- XSMT/XSMN: giải hai và ba chữ số chỉ quay một lần, nên cùng luật ấy chỉ dịch mức nền vài phần triệu. `core.regional_domain` không đổi.
- Kịch bản nghiên cứu tự sinh kỳ quay rút độc lập rồi so với mức nền của chính kỳ quay ấy: chúng nhất quán với nhau.
- `data/research/model_overhaul/forecast_ceiling.json` là số đo ngày 16-10-2026, giữ làm tư liệu.

## Kiểm chứng

- Mọi hàm của luật được so với phân số chính xác tính bằng một cài đặt khác (`tests/draw_law_helpers.py`), và bộ mô phỏng được so với
  chính các phân số ấy.
- `appear_rate` đúng tuyệt đối khi mọi số có phần bằng nhau. Với một dự báo không đều, nó dùng lượng bị loại TRUNG BÌNH sau mỗi lần
  quay thay vì lượng tuỳ số đã ra: lệch nhiều nhất 7·10⁻⁸ trên 47 dự báo LOTO đã công bố, 4·10⁻⁵ khi xác suất dao động ±40%. Một phép
  kiểm ghim cận ấy theo xác suất chính xác của bộ lấy mẫu.
- `tests/repo/test_loto_rate_has_one_source.py` đỏ khi mã Python, JS hay trang xuất bản tự viết lại công thức độc lập, tự mô phỏng 27 lần
  rút độc lập, hoặc giữ con số cũ.
- Đột biến: 40/40 làm phép kiểm đỏ; bản chưa đột biến xanh.
- Bước `cage_bayes` chậm thêm khoảng 5–10 giây trong lượt pipeline hơn 6 phút.
- Tái lập hai bảng số đo: `scripts/research/audit_draw_law.py`, dưới một giây.
