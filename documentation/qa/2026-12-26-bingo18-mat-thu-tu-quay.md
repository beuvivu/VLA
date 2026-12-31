# Bingo18 và Keno đứng yên từ 25-12-2026: bản sao mất thứ tự quay

## Hiện tượng

`vlm-results.yml` («VLM · Tự cập nhật kết quả từng sản phẩm Vietlott») xanh liền tới 25-12-2026 08:18 giờ VN, rồi đỏ mọi
lượt (hơn 70 lượt tới chiều 26-12). Bảng tóm tắt: Bingo18 dừng ở kỳ 202546 (24-12) với lỗi «bản sao chưa đủ tin»; Keno
dừng ở kỳ cuối của 25-12 (307871), không lỗi, trạng thái `behind_schedule` từ khoảng 12:50 ngày 26-12. Mega, Power, Lotto,
Max 3D, Max 3D Pro vẫn `caught_up`. `overdue-alarm.yml` báo đúng workflow này.

## Nguyên nhân

vietlott.vn trả trang thử thách Cloudflare cho runner, nên hai trò nhanh chỉ còn bản sao cộng đồng (`mirror`) và kho
lưu trữ thứ hai (`nhanaz`, chỉ dùng để đối chiếu).

- **Bingo18.** Từ kỳ 202547 (trưa 24-12) bản sao xếp ba mặt xúc xắc theo thứ tự tăng dần. Đo trên chính tệp của bản sao:
  ngày 15 → 23-12 khoảng 24% số kỳ có ba số tăng dần (đúng mức của thứ tự quay thật), ngày 24-12 là 63/159, ngày 25-12
  156/156. Kho thứ hai vẫn giữ thứ tự quay, nên 21 kỳ của 24-12 lệch ở phép đối chiếu và cổng
  `_vet_fast_mirror` từ chối cả bản sao. Đó là cổng làm đúng việc: kho lưu thứ tự quay (sổ chính thức có 74% kỳ không
  tăng dần) và `bingo18_tests` kiểm tần suất theo từng vị trí, nên nhập số đã sắp xếp sẽ tạo tín hiệu giả ở vị trí 1 và 3.
  Kho thứ hai ngừng có Bingo18 sau kỳ 202575, nên hiện không nguồn nào ngoài vietlott.vn còn thứ tự quay.
- **Keno.** Bản sao chỉ còn cập nhật vào cuối ngày. Ngày 24-12 lúc 16:22 nó đã có kỳ của chính ngày ấy; ngày 26-12 lúc
  16:57 nó vẫn dừng ở kỳ cuối 25-12. Kỳ Keno trong ngày chỉ có ở kho thứ hai với nhãn chưa xác minh, và kho không nhập
  nhãn ấy. Hết 13 giờ chờ (`MIRROR_GRACE`) thì trạng thái thành `behind_schedule`, đúng thiết kế.

## Sửa

1. Cổng thứ tự quay (`product_store.draw_order_lost`, luật `fast-mirror-draw-order-v1`). Lấy 30 kỳ mới nhất của bản sao
   có ba mặt không trùng hết. Nếu cả 30 kỳ cùng xếp tăng dần, hoặc cùng giảm dần, thì bản sao bị từ chối với lỗi «lost the
   draw order». Thứ tự quay thật cho mỗi kỳ như thế xác suất ≤ 1/3 để tình cờ tăng dần, nên 30 kỳ liền là ≤ 2·3⁻³⁰ ≈ 10⁻¹⁴.
   Trên 105 593 kỳ thật của sổ hạt giống, chuỗi dài nhất là 8 kỳ. Trước bản sửa, bản sao đã sắp xếp chỉ bị chặn nhờ kho thứ
   hai còn giữ thứ tự. Khi 21 kỳ lệch trôi ra khỏi cửa sổ đối chiếu 31 ngày, hoặc khi kho thứ hai cũng sắp xếp, số đã sắp
   xếp sẽ vào kho mà không phép kiểm nào thấy.
2. Bảng tóm tắt của workflow gọi đúng tên lỗi: «bản sao mất thứ tự quay».

Không nới ngưỡng nào. Workflow vẫn đỏ cho tới khi có nguồn đáng tin cho hai trò nhanh. Đó là báo động thật: sổ Bingo18 và
Keno đang thiếu kỳ.

## Kiểm chứng

- `vietlott/tests/test_fast_mirror_gate.py`: bản sao sắp xếp mọi kỳ mới bị từ chối và kho giữ nguyên; luật xét kỳ mới nhất
  có ba mặt khác nhau, tăng dần hay giảm dần đều bị bắt, một kỳ giữ thứ tự hay thiếu kỳ thì không. Đột biến: bỏ phép kiểm
  (luôn trả False) thì đỏ; bỏ nhánh giảm dần thì đỏ.
- `tests/repo/test_vietlott_update_summary.py`: thông điệp thật của engine hiện thành «bản sao mất thứ tự quay». Đột biến:
  gỡ dòng nhãn khỏi workflow thì đỏ.
- Chạy đồng bộ thật trên sổ hạt giống với bản sao hôm nay: Bingo18 bị từ chối với lỗi mới; Keno nhập 10 398 kỳ tới 307871,
  không đổi.

## Bổ sung 26-12-2026: nguồn trực tiếp cho Keno (chủ dự án duyệt nới luật)

Kho thứ hai có Keno gần thời gian thực dưới nhãn `xosovnm_net_api` (từ 06-08-2026). Nó mới trùng 5 kỳ với sổ chính thức,
nên không qua được ngưỡng 10 000 kỳ của bản sao. Nhưng nó trùng 4 459/4 459 kỳ với bản sao đã qua cổng. Chủ dự án chọn nới
luật cho riêng Keno.

Luật `fast-secondary-track-record-v1` (nguồn `nhanaz_live`, đứng ngay sau `mirror` trong chuỗi của Keno):

- Bản sao phải qua cổng của chính nó trong cùng lượt. Tập kỳ đã xác minh là sổ chính thức cộng bản sao ấy.
- Mỗi nhãn nguồn của kho thứ hai được xét riêng. Nhãn được nhận khi trùng ≥ 2 000 kỳ đã xác minh, trong đó ≥ 50 kỳ thuộc 31
  ngày gần nhất. Nhãn ấy cũng phải không lệch kỳ nào, không có hai kết quả khác nhau cho một mã kỳ, và không có dòng hỏng.
  Điều kiện 31 ngày bắt được một nguồn vừa đổi cách ghi, như bản sao Bingo18 ngày 24-12.
- Một nguồn lệch kỳ nào với bản sao thì phép đối chiếu cũng làm bản sao bị từ chối, như trước.
- Bản sao của Keno không còn kết thúc chuỗi: nó trễ cả ngày, nên lượt nào cũng hỏi thêm nguồn trực tiếp.

Kỳ đến từ nguồn trực tiếp có `last_advance_source` = `nhanaz_live`. Đến 31-12-2026, trong giờ bán vé Keno thành
`not_advancing` nếu 20 phút không có kỳ mới. Từ 31-12-2026 nguồn này được chờ 13 giờ như bản sao: kho thứ hai chỉ tải Keno
2–7 lần mỗi ngày, nên hạn 20 phút lượt nào cũng trễ.

Chạy thật trên sổ hạt giống: chỉ `xosovnm_net_api` được nhận (4 459 kỳ trùng, 3 040 kỳ trong 31 ngày, 0 lệch). Keno lên tới
kỳ 307985, tức hết ngày 26-12, không thiếu khoảng nào. Phép kiểm trong `vietlott/tests/test_fast_mirror_gate.py` có bốn đột
biến, mỗi đột biến bỏ một điều kiện (đủ kỳ, không trùng mâu thuẫn, kỳ gần đây, không dừng ở bản sao), và cả bốn đều làm phép
kiểm đỏ.

## Bổ sung 31-12-2026: Bingo18 lấy thứ tự quay từ kho thứ hai

Bản sao vẫn xếp ba mặt tăng dần, nên từ 26 → 30-12 cả 266 lượt `vlm-results.yml` đều đỏ. Kho thứ hai có Bingo18 trở lại
ngày 30-12 (nhãn `xemnhanh_vn`), từ kỳ 203370, và vẫn giữ thứ tự quay.

Luật `fast-mirror-ordered-v1` (nguồn `mirror_ordered`, đứng ngay sau `mirror` trong chuỗi của Bingo18) ghép hai nơi ghi:

- Ba mặt của một kỳ phải trùng ở CẢ bản sao lẫn kho thứ hai. Thứ tự lấy từ kho thứ hai. Kỳ chỉ có ở một nơi thì không nhập.
- Bản sao phải trùng ≥ 10 000 kỳ chính thức, không lệch mặt hay ngày nào. Thứ tự chỉ được phép lệch trong đoạn đã xếp.
- Mỗi nhãn của kho thứ hai phải trùng thứ tự ≥ 2 000 kỳ còn giữ thứ tự, có ≥ 50 kỳ chung trong 31 ngày gần nhất, không lệch
  kỳ nào, không có dòng hỏng hay trùng mâu thuẫn, và chính nó không có đoạn bị xếp.
- Kỳ nằm trong đoạn bản sao đã xếp mà không nơi nào còn thứ tự được bỏ qua và ghi vào `continuity.order_lost_gaps`. Kỳ thiếu
  ở chỗ bản sao còn giữ thứ tự vẫn chặn như trước.

Đo trên tệp thật ngày 31-12: 5 373/5 373 kỳ chung trùng mặt, 5 184/5 184 kỳ trùng thứ tự. Bingo18 đi từ kỳ 202546 lên
203529 và thêm 189 kỳ. Các kỳ 202576 → 203369 (794 kỳ, 25 → 29-12) không nơi nào còn thứ tự quay nên không vào kho: kho thứ
hai chỉ có 63 kỳ trong đó, dưới một nhãn khác cũng xếp ba mặt tăng dần, và luật loại nhãn ấy. Kho này chưa từng bù kỳ cũ
(0/5 373 dòng), nên chờ thêm cũng không có. Nếu sau này có nguồn giữ thứ tự của các kỳ ấy, lượt đồng
bộ kế tiếp tự nhập.

Phép kiểm trong `vietlott/tests/test_fast_mirror_gate.py`; 20 đột biến trên luật này đều làm phép kiểm đỏ.
