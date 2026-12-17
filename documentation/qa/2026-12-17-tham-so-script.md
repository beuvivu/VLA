# `--help` của script là chạy thật — 17-12-2026

## Phát hiện

21 trong 46 script Python dưới `scripts/` không đọc tham số dòng lệnh. Gõ `--help` để xem cách dùng thì script bỏ qua
tham số ấy và chạy việc thật. `extract_critical_css` và `replicate_top5_special` từng bị chạy nhầm như thế.

| Script khi gọi `--help` | Việc thật đã làm |
| --- | --- |
| `web/extract_critical_css` | Ghi lại `docs/assets/critical.css` và `src/web/critical_css_generated.py`. |
| `web/refresh_navigation` | Dựng lại `ui.css`, critical CSS và bọc lại khung cho mọi trang trong `docs/`. |
| `web/patch_csp_no_inline`, `web/optimize_index_dom` | Viết lại các trang trong `docs/`. |
| `research/replicate_top5_special` | Huấn luyện lại rồi ghi `data/research/model_overhaul/top5_replication.json`. |
| `research/demo_probability_losses` | Huấn luyện LightGBM với từng hàm mục tiêu trên toàn bộ lịch sử rồi in bảng (không ghi tệp). |
| Bảy script `browser/check_*` | Mở máy chủ và Chromium. Sáu script ghi ảnh cùng báo cáo vào `ui-browser-artifacts/`. |
| Bảy script `reference/inspect_reference_*` | Có `URLS` trong môi trường thì đi đọc trang tham chiếu. Không có thì thoát mã 1 hoặc 2. |
| Bốn kịch bản `release/*.sh` | Chạy cả bộ chốt phát hành và ghi lại `data/health.json`, `data/stats/…`, `models/` (`cau_keo_ml --force-train`) và trang trong `docs/`. |

Bốn kịch bản `.sh` cũng không đọc tham số, nên gặp cùng rủi ro.

Phép kiểm mới (mục dưới) chạy trên các script Python của `origin/main` (9cb43f2c) cho 21 đỏ và 25 xanh, trùng đúng 21 script
ấy. Trong bản sao kho không có `docs/` và `data/`, 21 script đỏ vì ba lý do:

| Lý do | Số script |
| --- | --- |
| Tạo hay ghi tệp, thư mục | 7 |
| Thoát mã khác 0 vì đã bắt đầu việc thật (thiếu `URLS`, thiếu `data/`, thiếu `ui.css`) | 11 |
| Không in cách dùng | 3 |

## Sửa

- **Mỗi script đọc tham số trước mọi việc.** Mẫu chung giống `scripts/web/stamp_only_change.py`: `def main(argv=None)`,
  và dòng đầu là `argparse.ArgumentParser().parse_args(argv)`. Đối tượng này không có mô tả, vì mã không đọc `__doc__`.
  - `check_stat_tables_browser.py` không có `main()`, nên nó đọc tham số ở đầu khối `__main__`, trước khi tạo thư mục ảnh.
  - Khối `__main__` vẫn gọi `main()` không đối số, tức là đọc `sys.argv`.
  - Không phép kiểm nào gọi `main()` của 21 script này. Hai phép kiểm nạp script qua `importlib` (`test_theme_bootstrap`,
    `test_html_tag_regexes`) chỉ gọi hàm khác, và việc đọc tham số nằm trong `main()`, nên nạp module không đọc `argv` của pytest.
- **Chạy không tham số giữ nguyên hành vi.** Các biến môi trường mà workflow truyền vẫn giữ nguyên: `URLS`, `START_URL`,
  `MAX_*`, `UI_SHARD`, `UI_CHROMIUM_*`. Chỉ một điều đổi: tham số lạ bị từ chối với mã 2, thay vì bị lờ đi.
- **Bốn kịch bản `.sh` có chốt tham số.** Chốt đặt ngay sau `set -Eeuo pipefail`, trước `cd "$ROOT"`.
  - `-h` hay `--help` in `usage:` rồi thoát mã 0.
  - Tham số khác bị từ chối với mã 2, giống argparse.
  - Không kịch bản nào đọc tham số trước đây, và các workflow gọi chúng không truyền tham số.
- **`check_landing_readability_browser.py` gộp vào `check_ui_browser.py`.** Đó là module phụ: không có khối `__main__`,
  chỉ có `check_ui_browser` nhập. Gọi nó với `--help` thì không làm gì và cũng không in gì. Gộp lại thì mọi tệp `.py` dưới
  `scripts/` đều là lệnh, và luật kiểm không cần ngoại lệ. Hàm `check_landing` chuyển nguyên văn sang.

## Phép kiểm

`tests/repo/test_script_help.py` chạy `--help` cho MỌI `scripts/**/*.py` (bằng Python) và `scripts/**/*.sh` (bằng bash).
Mỗi script chạy trong bản sao riêng gồm `scripts/` và `src/`, không có `docs/` hay `data/`, với
`PYTHONDONTWRITEBYTECODE=1`. Phép kiểm gỡ `VN_LOTTERY_ROOT` khỏi môi trường: job `test` của CI đặt biến này trỏ vào kho thật,
và các kịch bản `.sh` `cd` vào đó. Phép kiểm đòi ba điều:

1. Không tệp hay thư mục nào được tạo, sửa hay xoá. Thư mục có giá trị riêng trong ảnh chụp cây: bản đầu ghi `None` cho
   thư mục, trùng với «không có», và mẫu dựng sẵn bắt được ngay việc tạo thư mục bị lọt.
2. Mã thoát là 0.
3. Đầu ra bắt đầu bằng `usage: `.

Mỗi script được một bản sao riêng. Nếu dùng chung một bản sao, thư mục do script trước để lại sẽ che lệnh
`mkdir(exist_ok=True)` của script sau.

Thiếu thư viện bên thứ ba thì phép kiểm bỏ qua. Trên CI, job `test` cài đủ thư viện và đặt `TESTS_FORBID_SKIPS=1`, nên ở
đó việc bỏ qua là đỏ.

Luật được ghim trên tám mẫu dựng sẵn. Mỗi mẫu chạy với `VN_LOTTERY_ROOT` trỏ một thư mục khác, và thư mục ấy phải còn rỗng.

| Mẫu | Kết quả |
| --- | --- |
| Đúng | Xanh |
| Không argparse, có ghi tệp | Đỏ |
| Tạo thư mục rồi mới đọc tham số | Đỏ |
| Đọc dữ liệu rồi mới đọc tham số | Đỏ |
| Không argparse, chỉ in | Đỏ |
| `.sh` có chốt | Xanh |
| `.sh` không chốt, ghi tệp | Đỏ |
| `.sh` không chốt, `cd` theo `VN_LOTTERY_ROOT` rồi ghi tệp | Đỏ |

Thêm hai phép nữa: tập quét phải có `extract_critical_css` và `replicate_top5_special`, và mỗi script phải có bản sao riêng.

Đột biến, mỗi cái đều làm đỏ:

- Gỡ dòng đọc tham số ở `extract_critical_css`, `replicate_top5_special`, `check_stat_tables_browser`,
  `inspect_reference_pages` hay `patch_csp_no_inline`.
- Gỡ chốt của `release_check.sh` hay `number_integrity_check.sh`.
- Không gỡ `VN_LOTTERY_ROOT`, hay chạy `.sh` bằng Python.
- Đặt `OUT.mkdir` trước dòng đọc tham số của `check_ui_browser`.
- Bỏ thư mục khỏi ảnh chụp cây.
- Bỏ phép so mã thoát, phép so `usage:` hay phép so tệp bị ghi.
- Dùng chung một bản sao.
- Quét tập rỗng.

## Số đo

| | Trước | Sau |
| --- | --- | --- |
| Script trả lời `--help` đúng | 25/50 (Python 25/46, `.sh` 0/4) | 49/49 |
| Thời gian phép kiểm (máy phiên làm việc) | | ~45 giây |

Hầu hết thời gian là nạp numpy, pandas và scikit-learn của các script `research/`.

Kiểm hành vi khi chạy thật không tham số:

- `extract_critical_css.py` sinh lại `critical.css` và `critical_css_generated.py` trùng từng byte bản đang có.
- `check_ui_browser.py` (nay chứa `check_landing`) chạy trọn trên Chromium, thoát mã 0.
- `check_stat_tables_browser.py` cũng chạy trọn: 214 trạng thái, đúng con số của lần đo 10-12-2026.
- Job Chromium của CI chạy lại sáu script trình duyệt mà nó gọi. Không workflow nào gọi `check_traditional_results_page.py`.
