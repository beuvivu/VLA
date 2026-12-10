# Đường trúng cộng dồn và dải chọn bừa trên trang Live — 10-12-2026

## Vì sao

Ngày 10-12-2026 chủ dự án báo hiệu quả Cầu Kèo, soi cầu và dự báo máy học XSMB "đang giảm sút thấy rõ" và đề nghị
tinh chỉnh thuật toán. Đo lại trên sổ phỏng đoán đóng băng (`data/evaluation/prediction_board/`, 50 kỳ từ 21-10 đến
09-12-2026, 25 danh sách) không thấy hiệu quả giảm:

| Khoảng | Mục trúng | Kỳ vọng chọn bừa |
|---|---|---|
| 25 kỳ đầu (21-10 → 14-11) | 1 122 | 1 142 |
| 25 kỳ sau (15-11 → 09-12) | 1 178 | 1 145 |
| 10 kỳ cuối | 468 | 460 |

Riêng ML · Top 10 LOTO đi từ 68 xuống 49 mục, với kỳ vọng 59,4 ở mỗi nửa. Cả 50 kỳ của nó là 117/119, đúng mức chọn
bừa: nửa đầu gặp may, nửa sau gặp xui. Với 25 danh sách và nhiều cách chia kỳ, luôn tìm được một danh sách "sụt" cỡ ấy.

Xác suất đã công bố chấm 103 kỳ có kỹ năng log-loss so với nền z = −0,13 (Đặc Biệt) và −0,59 (LOTO); tháng nào cũng
nằm trong vùng 0. Độ tin hiện tại của Cầu Kèo LOTO và ML Đặc Biệt là 0, của ML LOTO là 0,18%.

Tinh chỉnh tham số theo các kỳ đã qua sẽ làm sổ quá khứ đẹp lên rồi hồi quy ở kỳ tới, đúng điều cổng thẩm định của
kho chặn. Vì vậy, thay vì đổi thuật toán, chủ dự án chọn làm cho trang tự trả lời câu hỏi «đợt sụt này có nằm trong
dao động ngẫu nhiên không».

## Thay đổi

- `evaluation.board_record` thêm `path` cho từng danh sách và cho cả họ:
  - `excess`: mục trúng trừ kỳ vọng, cộng dồn theo kỳ.
  - `lower` và `upper`: dải chọn bừa.
  - `outside`: chỉ số các kỳ đường ở ngoài dải; `first_outside`: kỳ đầu tiên ra ngoài.
  - `cover`: tỉ lệ đường mô phỏng nằm trọn trong dải.

  Cả họ có thêm `band_exits` (số danh sách từng ra ngoài dải) và `band_exits_expected` = Σ(1 − cover), tức số danh
  sách ra ngoài dải khi mọi danh sách chọn bừa. Tệp có thêm `dates` và `method.band`.
- Dải chọn bừa được dựng như sau:
  1. Rút 10 000 chuỗi kỳ quay công bằng, mỗi kỳ dùng đúng các mục danh sách đã công bố kỳ ấy, và cộng dồn mục trúng
     trừ kỳ vọng.
  2. Ở mỗi kỳ lấy phân vị thứ k từ dưới và thứ k từ trên của các đường mô phỏng, cùng một k cho mọi kỳ.
  3. Chọn k lớn nhất mà vẫn còn ≥ 95% đường mô phỏng nằm trọn trong dải ở MỌI kỳ (tìm nhị phân, độ phủ đơn điệu theo k).

  Nhờ vậy, một danh sách công bằng ra ngoài dải ở bất kỳ kỳ nào với xác suất khoảng 5%. Dải từng điểm 95% thì sau đủ
  nhiều kỳ đường công bằng nào cũng chạm, nên không dùng được. Dải bất đối xứng theo đúng phân phối: danh sách Đặc
  Biệt kỳ vọng 0,1 mục mỗi kỳ, nên đường của nó lệch hẳn về một phía.
- Mỗi kỳ quay có dòng ngẫu nhiên riêng, hạt giống là `(SEED, ngày kỳ quay)` (`board_record.band_picks`). Mọi danh
  sách của một kỳ dùng chung chỉ số kỳ mô phỏng của kỳ ấy, nên kỳ mới không đổi bước giả lập nào của kỳ cũ. Thêm một
  kỳ chỉ có thể làm k nhỏ đi, tức dải ở mọi kỳ đã qua chỉ nới ra. Một danh sách đang ở trong dải ở kỳ cũ không bỗng ra
  ngoài ở kỳ ấy.

  Bản đầu rút dải từ `rng` chung, sau mọi p. Khi gộp lượt pipeline tối 10-12, kỳ thứ 51 đổi toàn bộ chuỗi rút, và
  «Cầu LOTO theo đường đang chạy» bỗng ra ngoài dải ở kỳ 23-10, vượt cận trên đúng 1 mục, dù bản 50 kỳ không có điểm
  ấy. Tối nào một danh sách sát mép cũng có thể đổi như thế.
- Dải không dùng `rng` chính, nên mọi p, p Holm và kết luận của bảng giữ nguyên từng chữ (đã so với tệp của `main`
  cùng 51 kỳ).
- Trang Live (`src/web/assets/live-scorecard.js`), trong khối «Thành tích qua các kỳ đã quay»:
  - biểu đồ SVG dựng bằng `createElementNS`, ô chọn danh sách (mặc định gộp mọi danh sách);
  - chú giải và câu tóm tắt in TỪ tệp;
  - kỳ ở ngoài dải đánh dấu bằng vòng tròn rỗng;
  - không tooltip; SVG `aria-hidden`, nội dung đọc qua câu tóm tắt `aria-live`;
  - đường hỏng thì bỏ đúng danh sách ấy; đường của cả họ hỏng hoặc tệp cũ thì chỉ in bảng như trước.

## Số đo trên dữ liệu thật (51 kỳ, đến 10-12-2026)

- Gộp mọi danh sách: trúng 2 342 so với 2 332,6 (hơn 9,4 mục), dải ở kỳ cuối từ −148,6 đến +141,4, đường nằm trong
  dải suốt 51 kỳ.
- Cầu Kèo LOTO +5,8 (dải −24,2 … +26,8), ML LOTO −3,2, tổ hợp LOTO −0,2: cả ba nằm trong dải suốt 51 kỳ.
- Chỉ Cầu LOTO bạch thủ từng ra ngoài dải: ở dưới cận dưới bốn kỳ từ 24-10, đã trở lại trong dải. Chọn bừa kỳ vọng
  1,2 trên 25 danh sách ra ngoài dải; thực tế có 1.
- So bản 50 kỳ với bản 51 kỳ: mọi `excess` cũ giữ nguyên, cận dưới mọi kỳ cũ không tăng, cận trên không giảm, tập kỳ
  ở ngoài dải giữ nguyên.

## Kiểm thử và đột biến

`tests/evaluation/test_board_record.py`:

- 200 lịch sử công bằng: tỉ lệ danh sách ra ngoài dải nằm trong 5% ± 3σ.
  - Đột biến lấy dải min–max (rộng quá): đỏ.
  - Đột biến lấy dải từng điểm 95%: đỏ.
- Dải giữ mức 95% trên đường mô phỏng mới, độc lập với đường đã dùng để dựng dải.
- `excess` cuối bằng mục trúng trừ kỳ vọng của bảng; `outside` khớp các mảng. Danh sách biết trước kết quả vượt cận
  trên; danh sách không bao giờ trúng rơi dưới cận dưới.
  - Đột biến bỏ phần kỳ vọng: đỏ.
  - Đột biến chỉ xét cận trên: đỏ.
- Vẽ dải không đổi p nào. Đột biến rút dải trước khi tính p: đỏ.
- Thêm một kỳ chỉ nới dải của các kỳ đã hiện, không thêm kỳ ở ngoài dải. Đột biến quay lại rút từ `rng` chung: đỏ.
- Mỗi ngày kỳ quay một dòng rút riêng, phụ thuộc hạt giống. Đột biến cho các ngày cách nhau 3 ngày dùng chung dòng,
  và đột biến bỏ hạt giống: đỏ cả hai.

`tests/frontend/live-scorecard.test.mjs`:

- Đường, dải và nhãn ngày vẽ đúng vị trí; câu tóm tắt in từ tệp; chọn danh sách thì vẽ lại.
- Tệp cũ chỉ in bảng; đường hỏng hay `inside` không khớp `outside` thì bỏ đúng danh sách ấy.
- Đột biến lật trục dọc, bỏ dấu kỳ ở ngoài dải, bỏ câu so số danh sách ra ngoài dải, không đảo cận dưới khi dựng dải,
  bỏ kiểm thứ tự kỳ, bỏ kiểm `inside`: đỏ cả sáu.

Soi trên Chromium ở chế độ sáng, tối và bề rộng 390 px: không tràn ngang, không lỗi tập lệnh. Lỗi 404 duy nhất là
`data/live.json`, tệp không có trong kho khi soi cục bộ.

Bước `board_record` trên 51 kỳ chạy khoảng 9 giây CPU. Tệp `record.json` tăng từ 11,6 KB lên 76,0 KB, thêm khoảng
1,3 KB mỗi kỳ.

## Bổ sung tối 10-12-2026: biểu đồ phải thấy được

Sau khi gộp, chủ dự án báo «trang cộng dồn chưa có trên live». Tệp trên Pages trùng từng byte với `main`, và thẻ script
mang mã phiên bản, nên không phải lỗi triển khai hay bộ nhớ đệm. Biểu đồ nằm trong khối «Thành tích qua các kỳ đã quay»
đang đóng, đặt ở cuối bảng đối chiếu: cách đầu trang 10 444 px trên máy tính (trang dài 11 199 px) và 26 495 px trên
điện thoại. Phải cuộn hết bảng rồi bấm mở mới thấy.

Sửa trong `src/web/assets/live-scorecard.js`:

- Khối đứng ngay dưới câu tóm tắt của bảng đối chiếu, mở sẵn, tải `record.json` khi vào trang (một lần). Trên máy tính
  biểu đồ bắt đầu ở 873 px.
- Bảng chấm 25 danh sách và đoạn phương pháp thu vào «Bảng chấm từng danh sách» dưới biểu đồ, để không đẩy bảng đối chiếu
  trong giờ quay xuống thêm khoảng 1 500 px. Tệp cũ chưa có đường thì vẫn in bảng như trước.
- Tải hỏng thì có nút «Thử lại». Trước đó phải đóng rồi mở lại khối, cách này không còn hợp khi khối mở sẵn.

Phép kiểm `tests/frontend/live-scorecard.test.mjs` canh vị trí, trạng thái mở, số lần tải, bảng thu gọn và nút thử lại.
Năm đột biến đều đỏ: khối đóng mặc định, khối đặt cuối, không tải khi vào trang, bảng không thu gọn, nút không gắn.

