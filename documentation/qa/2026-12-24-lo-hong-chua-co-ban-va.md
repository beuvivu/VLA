# Lỗ hổng thư viện chưa có bản vá (24-12-2026)

## 1. Chuyện gì xảy ra

`dependency-audit.yml` xanh ngày 21-12 và đỏ ngày 24-12 mà không gói nào đổi bản: hai lỗ hổng mới được công bố.

| Gói | Mã | Hỏng khi nào | Bản vá |
|---|---|---|---|
| `lightgbm` 4.7.0 | CVE-2026-92786 | Tính SHAP trên một mô hình dạng chữ do kẻ xấu viết: ghi ra ngoài vùng nhớ | chưa có; 4.7.0 là bản mới nhất |
| `pillow` 13.0.0 | CVE-2026-137940 | Chia hai ảnh bằng `ImageMath` khi ảnh chứa số nhỏ nhất của kiểu 32 bit: chương trình dừng | chưa có; 13.0.0 là bản mới nhất |

Không có bản nào để nâng lên. Để nguyên thì lượt kiểm đỏ nhiều tháng, và một lỗ hổng mới thật sự nguy hiểm sẽ lẫn vào màu đỏ ấy.

## 2. Mã của kho có đi qua chỗ hỏng không

- **LightGBM.** Chỗ duy nhất đọc mô hình dạng chữ là `vietlott/src/vlm/forecast/models.py` (`TreeExpert.from_dict`): mô hình do
  chính engine huấn luyện và lưu trong bộ nhớ đệm của Actions. Nó chỉ gọi `predict` thường. Phòng nghiên cứu
  (`src/research/ml_engine/selection.py`) có tính SHAP, nhưng trên mô hình vừa huấn luyện trong cùng tiến trình.
- **Pillow.** Kho không import Pillow. Nó có mặt vì matplotlib dùng nó để ghi PNG, và không nơi nào gọi `ImageMath`.

Kẻ sửa được mô hình đã lưu thì cũng chạy được mã tuỳ ý qua `joblib` (`SECURITY.md`), nên lỗ hổng thứ nhất không mở thêm đường nào.

## 3. Cách xử lý

`.github/accepted-vulnerabilities.json` khai từng lỗ hổng đã xem xét: gói, bản, mã, lý do, chuỗi mã không được xuất hiện, ngày xem
và hạn xem lại. `scripts/ops/audit_report.py` đọc kết quả JSON của `pip-audit` và chỉ bỏ qua một lỗ hổng khi đủ mọi điều kiện:

- chưa có bản vá;
- gói vẫn đúng bản đã xem;
- chưa quá hạn xem lại.

Thiếu một điều kiện là lượt kiểm đỏ lại. Mọi lỗ hổng không có trong danh sách vẫn đỏ như trước. Lỗ hổng được bỏ qua vẫn hiện
trong bảng tóm tắt của mỗi lượt, kèm lý do và hạn.

Lượt kiểm cũng ghi bảng vào nhật ký và một dòng `::error` cho mỗi mục đỏ. Trước đó nhật ký chỉ có «Found 2 known
vulnerabilities», phải mở trang tóm tắt mới biết gói nào.

## 4. Khi lượt kiểm đỏ

1. «đã có bản vá»: nâng gói lên bản ấy, rồi xoá mục trong danh sách. Đổi bản `lightgbm` thì so lại đầu ra pipeline
   (`2026-11-01-python-3-15-va-dong-bo-keno.md`).
2. «quá hạn xem lại» hoặc «chỉ mới xem xét ở bản …»: làm lại mục 2 ở trên với mã hiện tại, rồi dời hạn, tối đa 100 ngày.
3. «chưa ai xem xét»: ưu tiên nâng bản hoặc bỏ gói. Chỉ khai vào danh sách khi không có bản vá VÀ mã không đi qua chỗ hỏng.

## 5. Phép kiểm

`tests/repo/test_dependency_audit.py`, 30 phép: từng điều kiện ở đúng biên của nó, lỗ hổng cũ không che lỗ hổng mới, kết quả rỗng
hay hỏng không bao giờ xanh, khối `run:` của cả hai job chạy thật với `pip-audit` giả, và danh sách đang dùng: đủ lý do, hạn không
quá 100 ngày, bản khai trùng bản ghim, chuỗi `pred_contrib`, `model_file=`, `ImageMath` không có trong mã. 37 đột biến đều đỏ.

Hạn xem lại chỉ được chấm trong lượt kiểm lỗ hổng, không trong bộ kiểm: tới ngày ấy CI của mọi PR vẫn chạy như thường.
