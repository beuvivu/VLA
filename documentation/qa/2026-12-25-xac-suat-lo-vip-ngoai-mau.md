# Xác suất in của Lô VIP: co về mức chọn bừa khi không có kỹ năng ngoài mẫu — 25-12-2026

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

Walk-forward 3 880 kỳ của Lô VIP (10-03-2016 → 24-12-2026), xác suất in chia theo phân vị:

| xác suất in | lượt | trung bình in | thực tế |
|---|---|---|---|
| 0,0228–0,0286 | 9 700 | 0,0276 | 0,0301 |
| 0,0286–0,0296 | 5 820 | 0,0291 | 0,0290 |
| 0,0296–0,0301 | 1 940 | 0,0298 | 0,0351 |
| 0,0301–0,0306 | 970 | 0,0303 | 0,0247 |
| 0,0306–0,0317 | 776 | 0,0310 | 0,0271 |
| 0,0317–0,0369 | 194 | 0,0334 | 0,0155 |

Hiệu chỉnh NGƯỢC ở đầu bảng: xác suất in càng cao thì càng ít về. Log-loss ngoài mẫu kém mức nền 0,13%.
Nguyên nhân: Platt gộp điểm của mọi khối trước, mà mỗi khối là một mô hình khác với C khác (C = 10⁻⁴ cho
điểm hẹp, C = 10⁻³ cho điểm rộng), nên khối đang chạy (C = 10⁻³) bị ngoại suy: con 01 in 3,48% (×1,17 nền).

## Sửa

Lô VIP theo đúng luật chung của thành phần học (`ml_train.model_trust`): độ tin = clip(20·s, 0, 1), s là
kỹ năng log-loss và Brier (lấy nhỏ hơn) của chính các xác suất thô đã in NGOÀI MẪU ở các khối trước so
với P(X ≥ 2) của kỳ quay công bằng; xác suất in = độ tin·thô + (1 − độ tin)·nền. Dưới `MIN_CALIBRATION`
lượt thì độ tin = 0. Năm con được chọn không đổi (thứ hạng theo điểm của mô hình), nên `benchmark.json` và
phép kiểm tiến cứu không đổi. `vip.json` mang `raw_probability`, `model.trust`, `trust` của từng khối và
`backtest.predicted_raw`; `MEASURE_VERSION` 10 → 11.

Sau khi sửa: độ tin của 16 khối là 0 trừ một khối (0,0095); log-loss ngoài mẫu của xác suất in kém nền
5·10⁻⁶ tương đối (trước: 1,3·10⁻³); năm con kỳ 25-12 in 2,97% = mức chọn bừa.

## Kiểm thử

`tests/forecast/test_multi_hit_forecast.py`: độ tin chỉ đo trên xác suất in trước khối; xác suất thô
nhiễu, đảo ngược, hằng số hay ít lượt ra độ tin 0; tín hiệu cài sẵn vẫn được tìm ra với độ tin 1 và xác
suất in khớp tỉ lệ trúng. Đột biến: bỏ phép co → ba phép kiểm đỏ; độ tin luôn 1 → một phép kiểm đỏ.
`tests/evaluation/test_published_calibration_audit.py` ghim luật chấm của kịch bản đo.
