# Chấm mọi xác suất đã ghi trong sổ phỏng đoán với kết quả thật — 25-12-2026

Chủ dự án báo: «các tính toán xác suất dựa trên thống kê dạo gần đây luôn sai và không được chuẩn xác».

## Đo trước khi sửa

`scripts/research/audit_published_calibration.py` chấm mọi xác suất đã ghi trong sổ phỏng đoán
(`data/evaluation/prediction_board/*.json`, 65 kỳ 21-10 → 24-12-2026) với kết quả thật. `skill` là
1 − log-loss / log-loss của mức nền; `slope` là hệ số hồi quy của (trúng − nền) theo (xác suất − nền):
âm nghĩa là số được đẩy lên lại về ít hơn.

| danh sách | kỳ | mục | xác suất | nền | thực tế | skill | slope |
|---|---|---|---|---|---|---|---|
| ensemble-loto | 65 | 650 | 0,2385 | 0,2377 | 0,2446 | −0,00006 | −5,9 |
| ensemble-de | 65 | 650 | 0,0102 | 0,0100 | 0,0077 | −0,0016 | −15,6 |
| cau-keo-loto | 65 | 650 | 0,2379 | 0,2377 | 0,2538 | +0,00004 | 55,1 |
| ml-loto | 65 | 650 | 0,2379 | 0,2377 | 0,2262 | −0,00001 | −19,0 |
| agents-loto | 65 | 325 | 0,2407 | 0,2377 | 0,2215 | −0,0011 | −7,6 |
| agents-de | 65 | 325 | 0,0114 | 0,0100 | 0,0123 | −0,0035 | −0,7 |
| path-loto-stable | 65 | 650 | 0,2381 | 0,2377 | 0,2615 | +0,0001 | 49,4 |
| **vip** | 65 | 325 | **0,0313** | 0,0297 | 0,0246 | **−0,0070** | −4,6 |

Mọi danh sách nằm trong vùng chọn bừa (`board_record`: không danh sách nào có p Holm < 1). Hai danh
sách in xác suất lệch nền rõ nhất là hệ ba tác tử (đã sửa ở PR #284) và Lô VIP.

Phép co của Lô VIP (độ tin đo ngoài mẫu) đã vào kho ở PR #286, cùng chẩn đoán với bản nháp PR #285.
PR #285 chỉ còn giữ kịch bản đo này, để mỗi lần nghi xác suất in sai có thể chấm lại toàn bộ sổ phỏng đoán.

## Cách đọc

- `skill` âm và `slope` âm cùng lúc là dấu hiệu xác suất in đẩy sai số: số được nâng lên lại về ít hơn.
  Trên 65 kỳ, mọi `skill` có độ lớn dưới 1%, tức không danh sách nào cách mức chọn bừa đủ để đo được.
- Sổ đã ghi giữ nguyên xác suất lúc ghi. Các danh sách sửa sau ngày ghi (hệ ba tác tử PR #284, Lô VIP PR #286)
  chỉ đổi trên sổ từ kỳ sau bản sửa; chạy lại kịch bản sau vài chục kỳ để thấy phần mới.
- Danh sách không ghi xác suất (`prob` rỗng: cầu, xiên, dàn) không được chấm ở đây; `board_record` chấm chúng theo kỳ.

## Kiểm thử

`tests/evaluation/test_published_calibration_audit.py` ghim luật chấm (Đặc Biệt thuộc tập, LOTO đủ nháy, xiên đủ số)
và hai trường hợp dựng sẵn: danh sách nâng nhầm số trượt cho `skill` và `slope` âm; danh sách in đúng nền cho `skill` = 0.
