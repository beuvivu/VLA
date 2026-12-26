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
