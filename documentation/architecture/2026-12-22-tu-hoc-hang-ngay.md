# Tự học hằng ngày — thiết kế

Ngày 22-12-2026. Yêu cầu của chủ dự án: «tự học chuyên sâu hàng ngày, tích lũy kiến thức và dữ liệu, kinh nghiệm để trở lên
thông minh hơn».

Kiểm chứng và số đo: [`qa/2026-12-22-tu-hoc-hang-ngay.md`](../qa/2026-12-22-tu-hoc-hang-ngay.md).

| Phần | Tệp |
| --- | --- |
| Bộ học | `src/forecast/self_study.py` |
| Trang | `src/pages/build_self_study.py` → `docs/tu-hoc.html`, `src/web/templates/self_study.css` |
| Số đo của kỳ mới nhất | `data/forecast/self_study/summary.json` |
| Giả thuyết đã đóng băng, ngày khởi động, ngân sách sai | `data/research/hypotheses/self_study.json` |
| Nhật ký từng kỳ | `data/research/hypotheses/self_study.csv` |
| Phép kiểm trên lịch sử công bằng và lịch sử có cài tín hiệu | `scripts/research/benchmark_self_study.py` |

## 1. «Thông minh hơn» đo bằng gì

Kỳ quay đã kiểm là ngẫu nhiên, nên không bộ học nào làm xác suất trúng của một con số tăng lên. Có bốn thứ thật sự tăng sau
mỗi kỳ, và trang in cả bốn:

- **Độ chắc của kiến thức.** Mỗi căn cứ chọn số có một khoảng sai số. Thêm kỳ thì khoảng ấy hẹp lại: LOTO từ ±4,5% (đầu
  2017) xuống ±1,6%, Đặc Biệt từ ±27% xuống ±9,7%.
- **Số giả thuyết đã thử rồi loại.** Bộ học tự ghép căn cứ thành giả thuyết, đóng băng, rồi chấm bằng các kỳ sau đó.
- **Kinh nghiệm.** Nó đo xem kết quả đẹp trên quá khứ còn giữ được bao nhiêu khi gặp kỳ mới.
- **Khả năng bắt một độ lệch thật.** Nếu máy quay lệch, bộ học phải nhận ra. Phần này kiểm được bằng lịch sử có cài sẵn tín
  hiệu.

## 2. Vì sao cần thêm một bộ học

| Bộ đã có | Học gì | Chỗ thiếu |
| --- | --- | --- |
| `online_learning` | trọng số của các chuyên gia đang dùng (Hedge hai trí nhớ) | chỉ học từ ngày có sổ (86 kỳ) |
| Hệ ba tác tử | trọng số của ba tác tử | 64 kỳ |
| `cage_bayes` | chữ số lồng chục, đơn vị | một câu hỏi duy nhất |
| `knowledge_base` | luật «a về → b về kỳ sau» | mỗi luật chỉ nói về một cặp số nên học rất chậm |

Lấy một luật «a về → b về» đưa tỉ lệ của b từ 23,82% lên 25%. Mỗi lần a về, luật ấy cho 0,0004 nat bằng chứng, tức khoảng
0,036 nat một năm. Ngưỡng thấp nhất của kho tri thức là 3 290 (8,1 nat), nên luật cần hơn 200 năm mới được xác nhận. Một căn cứ
như «số vừa về kỳ trước» xếp hạng cả 100 số ở mọi kỳ. Cùng cỡ hiệu ứng ấy (số vừa về có tỉ lệ 25%), nó cho khoảng 5,4 nat một
năm, nên chạm ngưỡng 21 000 (10 nat) sau khoảng hai năm.

Bộ học mới không thay bộ nào. Phần bầu chọn có trọng số giữa các thành phần đang dùng vẫn chỉ có ở `online_learning`, và 60
luật của kho tri thức vẫn được chấm theo đúng luật lúc đăng ký.

## 3. Mỗi tối nó làm gì

Bước chạy sau `special_methods` trong pipeline, khoảng 12 giây. Nó đọc lại toàn bộ `data/xsmb.csv` từ đầu, nên một kỳ được sửa
trong sổ chuẩn tự vào phép tính.

1. **Chấm lại 62 căn cứ quen thuộc** (35 cho LOTO, 27 cho Đặc Biệt): khoảng vắng, nóng – lạnh, kỳ trước, quan hệ số, đầu – đuôi,
   Đặc Biệt kỳ trước, lịch, cầu vị trí. Danh sách ở `self_study.IDEAS`.
2. **Thử 1 265 giả thuyết ghép**: hai căn cứ khác nhóm nhân với nhau, hoặc một căn cứ chỉ xét riêng một thứ trong tuần. Giả
   thuyết mạnh nhất chưa ghi nhận mà có |z| ≥ 2,5 thì được đóng băng. Mỗi kỳ ghi nhận nhiều nhất một giả thuyết cho LOTO và một
   cho Đặc Biệt.
3. **Chấm mọi giả thuyết đã đóng băng** chỉ trên các kỳ SAU ngày ghi nhận.
4. **Rút kinh nghiệm**: mỗi 365 kỳ, lấy 20 giả thuyết đẹp nhất trên quá khứ rồi xem chúng ra sao trong 365 kỳ kế tiếp.
5. **Trộn mọi căn cứ và giả thuyết thành một dự báo**, tính thành tích đi tiến, rồi ghi một dòng nhật ký.

Căn cứ cho kỳ t chỉ đọc các kỳ trước t, cộng với ngày của kỳ t (thứ, ngày, tháng), vốn biết trước. Phép kiểm đổi một kỳ giữa sổ
và buộc mọi điểm trước nó giữ nguyên.

## 4. Cách chấm một căn cứ

Mỗi căn cứ cho 100 số một điểm trước giờ quay. Điểm được chuẩn hoá trong từng kỳ thành z (trung bình 0, phương sai 1). Mô hình
của căn cứ là phân phối nghiêng `q(n) ∝ exp(θ·z_n)`: θ = 0 là chọn bừa, θ > 0 là số điểm cao về nhiều hơn.

Hai số cuối của 27 giải là 27 lần rút đều và độc lập khi máy quay công bằng (Đặc Biệt là một lần). Tỉ số hợp lý của kỳ t vì
thế tính được chính xác, không xấp xỉ:

    log LR_t(θ) = θ·Σ z(số về) − m·ln( trung bình của exp(θ·z) )      m = 27 hoặc 1

- **Bằng chứng** là trung bình của tích LR trên lưới θ hai phía. Đây là một e-process: dừng ở kỳ nào cũng hợp lệ, và xác suất nó
  từng vượt ngưỡng 1/a khi máy quay công bằng không quá a.
- **Khoảng 95%** của θ là tập các θ mà hỗn hợp trên không vượt chúng quá 20 lần. Khoảng này cũng đúng ở mọi thời điểm, nên nhìn
  mỗi ngày không làm nó sai đi.
- Trang đổi θ thành **tỉ lệ về của 10 số đứng đầu** theo căn cứ ấy, đặt cạnh tỉ lệ khi chọn bừa. Ở mỗi kỳ căn cứ có điểm,
  lấy đúng xác suất mà mô hình `q` gán cho mười số điểm cao nhất, rồi lấy trung bình các kỳ (`draw_rates`, `mean_rates`;
  phép nội suy theo θ tự tăng bậc tới khi sai số không đáng kể).
  Đừng rút gọn thành `0,01·exp(θ × điểm trung bình)`: bản đầu làm thế, bỏ mẫu số của `q`, và lệch tới 1,2% giá trị trên sổ thật.
  Khoảng 95% của tỉ lệ là giá trị thấp nhất và cao nhất trên CẢ khoảng θ (`rate_range`), không chỉ ở hai đầu mút: khi điểm dồn vào
  một số, 27 lần quay LOTO cứ trúng lại số ấy, nên tỉ lệ về của mười số tăng rồi giảm theo θ.

| Trạng thái của căn cứ | Điều kiện |
| --- | --- |
| `co-bang-chung` | e trên các kỳ sau ngày khởi động đã vượt ngưỡng |
| `theo-doi` | lệch rõ trên toàn sổ (p sau Holm < 0,05 trong nhóm của nó) nhưng chưa được kỳ mới xác nhận |
| `loai` («Hơn kém dưới 5%») | cả khoảng 95% nằm trong ±5% quanh mức chọn bừa |
| `chua-du` | khoảng còn rộng hơn thế |

| Trạng thái của giả thuyết tự tìm | Điều kiện, chỉ tính kỳ sau ngày ghi nhận |
| --- | --- |
| `co-bang-chung` | e trên kỳ sau ngày khởi động đã vượt ngưỡng của nó |
| `khong-giu` | hiệu ứng lúc ghi nhận nằm ngoài khoảng 95% đo được sau đó, và z sau đó < 1,96 |
| `con-dau-hieu` | z sau đó ≥ 1,96; may rủi cũng cho 2,5% số giả thuyết ở mức này |
| `dang-kiem` | chưa đủ kỳ để nói |

## 5. Ngân sách sai

Mọi phép kiểm trên kỳ mới dùng chung một ngân sách α = 1%, chia đều cho 2 chế độ × 3 phần (căn cứ, giả thuyết tự tìm, dự báo):

| Phép kiểm | Ngưỡng e |
| --- | --- |
| Dự báo trộn, mỗi chế độ | 600 |
| Căn cứ LOTO / Đặc Biệt | 21 000 / 16 200 (600 × số căn cứ) |
| Giả thuyết tự tìm thứ k | 600 ÷ s(k), với s(k) = 1 ÷ (2,1097·(k+1)·ln²(k+1)), tổng mọi s(k) bằng 1 |

Vậy xác suất để bộ học từng báo nhầm một căn cứ nào đó, dù chạy bao lâu, không quá 1%. Đổi luật thì mở lần khởi động mới với
nửa ngân sách, nên tổng mọi lần không quá 2%.

Phần đo trên quá khứ (z, khoảng 95%, `con-dau-hieu`) là mô tả. Nó không bao giờ tự thành bằng chứng.

## 6. Dự báo của bộ học

Dự báo là hỗn hợp Bayes có chia sẻ cố định (fixed-share, 5·10⁻⁴ mỗi kỳ). Dự báo đều giữ 1/2 trọng số ban đầu, 62 căn cứ chia
nhau 1/4, giả thuyết tự tìm nhận dần 1/4 còn lại theo s(k) từ kỳ sau ngày ghi nhận.

Cận tất định: tổng log-loss không bao giờ kém dự báo đều quá `ln 2 + 5·10⁻⁴·T` nat. Bộ học có thể vô ích nhưng không thể làm
hại nhiều.

Bộ học **chạy bóng**. `promotion` đòi hai điều cùng lúc: z đi tiến ≥ 2,326, và e trên kỳ mới vượt 600. Khi cả hai đạt, trang và
sổ đăng ký mô hình nói «đủ điều kiện xét»; việc đưa vào tổ hợp vẫn là một quyết định riêng.

## 7. Sổ sách

- `self_study.json` giữ luật đóng băng (`config`), ngày khởi động (`launched_on`), ngân sách (`alpha`), kỳ cuối đã tìm (`through`)
  và mọi giả thuyết kèm ngày ghi nhận. Giả thuyết đã ghi thì không sửa, không xoá.
- `self_study.csv` chỉ nối thêm. Dòng tới ngày khởi động mang nhãn `dung-lai` (dựng lại từ sổ kết quả, mỗi dòng chỉ dùng dữ liệu
  trước nó); dòng sau đó mang nhãn `hang-ngay`.
- Mỗi tối bộ học tính lại 60 kỳ cuối và so với nhật ký. Lệch quá 10⁻⁶ thì `journal_consistent` thành sai và trang nói ra.
- Chạy lại trên cùng dữ liệu cho cùng tệp. Chạy một lần sau nhiều kỳ cho cùng sổ như chạy từng tối.

Đổi `CONFIG`, `GRID` hoặc danh sách `IDEAS` là đổi luật: sổ cũ được cất nguyên vào `retired`, việc chấm trên kỳ mới bắt đầu lại,
ngân sách còn một nửa. Khi ấy phải tăng `VERSION`.

## 8. Tích hợp

- Trang «Tự học hằng ngày» nằm trong nhóm Dự báo › Mô hình AI/ML. Mọi câu nhận xét lấy từ `summary["reading"]`, tức in từ số đo.
- `production_audit` đỏ khi bộ học không theo kịp kỳ mới nhất (`ADAPTIVE_LEARNERS`).
- Sổ đăng ký mô hình có mục `xsmb/self_study`, luôn ở trạng thái `shadow`.
- Bảng «Các bộ học khác của hệ thống» trên trang đọc từ sổ đăng ký mô hình, không chép số.

## 9. Những gì nó không làm

- Không làm tăng xác suất trúng, và trang nói thẳng điều đó bằng số đo.
- Không tự sửa mã, không tự thêm căn cứ mới ngoài phép ghép đã khai.
- Không đưa dự báo vào tổ hợp, sổ phỏng đoán (`prediction_board.SOURCES`) hay trang Live.
