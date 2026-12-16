# Phép kiểm bị bỏ qua ở mọi lượt CI — 16-12-2026

## Phát hiện

Job «Kiểm thử thống kê, AI/ML và quy trình nghiên cứu» của `ci.yml` báo `4553 passed, 26 skipped` ở mọi lượt. Máy phiên
làm việc ra đúng con số ấy. Phép kiểm bị bỏ qua thì không thể đỏ, nên 26 phép kiểm này chưa từng canh gì trên CI.

| Nhóm | Số phép | Vì sao bỏ qua |
| --- | --- | --- |
| Trình duyệt trong `tests/web/` và `tests/pages/` | 25 | Job kiểm chính không cài playwright. Job Chromium chỉ gọi `test_app_shell.py::test_touch_can_reach_every_navigation_link_on_a_phone` và `test_phone_controls_browser.py`, và cài mỗi playwright với pytest, không đủ thư viện cho hai phép đo trong `tests/pages/`. |
| `test_evidence_browser.py`, `test_pair_marking_browser.py` | (trong 25) | Không job nào gọi chúng. Cả hai còn trỏ Chromium vào đường dẫn cứng `/opt/pw-browsers/chromium-1194/…`, không có trên runner lẫn máy này, nên có playwright vẫn bỏ qua cả tệp. |
| `test_pick_diversity.py::test_the_published_top_files_respect_the_cap_on_the_real_28_09_vector` | 1 | Đọc vector xác suất 28-09-2026 từ lịch sử git, vì `cleanup_artifacts` đã dọn tệp sau 45 ngày. CI clone nông nên không có lịch sử ấy. |

Engine cũng có một phép như vậy: `vietlott/tests/test_fallback_sources.py::test_v130_snapshot_import` đòi chương trình
DuckDB CLI để ghi Parquet mẫu. Runner không có chương trình ấy, nên phép kiểm luôn bỏ qua, dù gói `duckdb` (phụ thuộc chính
của engine) ghi được Parquet.

Chạy lại các phép trình duyệt với Chromium thì 1 phép đỏ:

- `test_page_widgets_never_cover_links_in_the_open_menu` đòi đúng 13 mục ở nhóm thứ năm của menu.
- Đợt gộp nhóm thống kê 13-12-2026 đã dời nhóm «Dự báo» vào chỗ ấy, và nhóm này có 7 mục.
- Phép kiểm đã mục từ hôm ấy mà không lượt CI nào thấy.

## Sửa

- **Một lối vào Chromium.** `tests/browser_helpers.py` thay bốn bản chép hàm mở trình duyệt:
  - `chromium()` mở trình duyệt, `browser_module()` nạp playwright hoặc PyMuPDF.
  - Khi `UI_BROWSER_REQUIRED=1`, thiếu thư viện hay mở trình duyệt hỏng là ĐỎ; ngoài CI thì vẫn bỏ qua như trước.
  - `UI_CHROMIUM_EXECUTABLE` chọn tệp chạy. Đường dẫn cứng `chromium-1194` đã gỡ.
  - `fitz` đổi thành `pymupdf`, vì tên cũ đã bị khai là sắp gỡ.
- **CI chạy mọi phép trình duyệt.** Job `test` cài `playwright==1.55.0` (cùng bản job Chromium), `pymupdf==1.28.2` và
  Chromium, rồi chạy với `UI_BROWSER_REQUIRED=1`.
- **CI không chấp nhận phép bỏ qua.** `tests/conftest.py` đổi mọi phép bỏ qua thành đỏ khi `TESTS_FORBID_SKIPS=1`. Luật
  phủ ba dạng: bỏ qua trong hàm, cả tệp, và tham số rỗng (phép kiểm quét tập rỗng). Job `test` đặt biến ấy. xfail không
  bị tính.
- **Phép kiểm đã mục.** `test_page_widgets_never_cover_links_in_the_open_menu` nay mở lần lượt MỌI nhóm của menu.
  - Số mục mỗi nhóm lấy từ `ui_theme.SITE_NAV`, không viết cứng.
  - Phép kiểm cũ chỉ soi một nhóm.
- **Vector 28-09.** Hai cột `number`, `prob` của tệp đã công bố được ghim thành
  `tests/fixtures/predict_next_loto_all_2026-09-28.csv`.
  - Giá trị chép nguyên chữ từ commit a1aa0743, nơi phép kiểm cũ đọc.
  - Phép kiểm thêm điều kiện: đủ 100 số, mỗi số một lần.
- **Engine.** `test_v130_snapshot_import` ghi Parquet bằng gói `duckdb`.

## Phép kiểm canh

- `tests/repo/test_ci_browser_shards.py` canh bốn điều:
  - Không tệp nào dưới `tests/` nạp playwright, PyMuPDF hay `fitz` ngoài helper. Phép dò đọc cây cú pháp, nên chuỗi
    nhắc tên không bị tính; luật được ghim trên mẫu dựng sẵn.
  - Job `test` cài playwright, PyMuPDF và Chromium trước `release_check.sh`, và đặt cả hai biến môi trường.
  - Helper trả kết cục «đỏ» khi CI đòi trình duyệt và «bỏ qua» khi không đòi, đo trên playwright giả.
  - Luật cấm bỏ qua cho đúng mã thoát trên bốn mẫu: bỏ qua trong hàm, bỏ qua cả tệp, tham số rỗng, xfail.
- Đột biến, 20 bản, đều đỏ:
  - 6 bản trên CI và helper: bỏ biến môi trường, bỏ bước cài Chromium, bỏ PyMuPDF, chèn `importorskip` vào một phép kiểm,
    và hai nhánh của helper.
  - 4 bản trên luật cấm bỏ qua: đổi so sánh biến môi trường, bỏ phép đổi kết cục, bỏ móc thu thập, bỏ biến trên CI.
  - 1 bản trên phép kiểm menu: chèn một khối nổi đè lên menu, và đúng ba mục bị che được báo.
  - 1 bản trên vector 28-09: tắt `diversified_order` cho LOTO.
  - 1 bản trên engine: bộ đọc Parquet chỉ lấy một dòng.
  - 4 bản trên giấy phép engine.
  - 3 bản trên luật chú thích trong đoạn Python nhúng: hỏng biểu thức tìm heredoc, bỏ phần đọc heredoc, chèn lại
    docstring vào `release_check.sh`.

  Bản đột biến đầu của nhánh «bỏ qua» làm phép kiểm tự bỏ qua thay vì đỏ, vì ngoại lệ bỏ qua thoát ra ngoài. Phép kiểm
  nay bắt kết cục tường minh. Kiểm tra `wasxfail` trong luật cấm bỏ qua là mã chết (móc của pytest đổi xfail sau móc
  của kho) và đã gỡ; mẫu xfail vẫn ghim hành vi ấy.

## Ba chỗ lọt luật khác tìm thấy cùng đợt

- **Chú thích trong mã.** `scripts/release/release_check.sh` còn một docstring trong đoạn Python nhúng (heredoc).
  - Phép kiểm không chú thích chỉ soi dòng `#` của tệp shell và workflow.
  - Nay nó đọc cả 27 đoạn `python - <<…` nhúng trong `*.sh` và workflow, và đòi tìm thấy ít nhất 20 đoạn, để một biểu
    thức hỏng không thu tập quét về rỗng.
  - Docstring đã gỡ.
- **Giấy phép của engine.** setuptools báo bảng `project.license` và phân loại `License ::` thôi được nhận khi dựng gói sau
  18-02-2027. Mỗi lượt `pip install -e vietlott` trên runner in 9 cảnh báo ấy.
  - `vietlott/pyproject.toml` nay khai `license = "MIT"`, `license-files = ["LICENSE"]` và `setuptools>=77`.
  - Dựng wheel: 0 cảnh báo; METADATA 2.4 mang `License-Expression: MIT`; tệp `LICENSE` nằm trong `dist-info/licenses/`.
  - `vietlott/tests/test_packaging.py` canh, qua 4 đột biến.
- **Mã hoá tệp.** Hai chỗ đọc JSON không khai mã hoá đã sửa: `vlm.tools.gap_analyzer` và
  `scripts/browser/check_vietlott_ui_browser.py`. Trên Windows chúng đọc theo mã trang của hệ điều hành. Sau sửa,
  `ruff --preview --select PLW1514` sạch trên `src`, `scripts`, `vietlott/src`.

## Ảnh runner: playwright 1.55 không chạy trên `ubuntu-latest`

Lượt CI đầu của PR đỏ ở bước cài Chromium của job `test`: `Playwright does not support chromium on ubuntu26.04-x64`.
`ubuntu-latest` nay là Ubuntu 26.04, còn playwright 1.55.0 (bản ghim của kho) chỉ biết tới 24.04. Job Chromium đã ghim
`ubuntu-24.04` từ trước nên không gặp.

- Job `test` và ba workflow đo trang tham chiếu (`inspect-reference-icons/layout/shell.yml`, chạy tay, lần cuối 09-2026)
  cùng cài playwright 1.55 trên `ubuntu-latest`. Cả bốn nay chạy trên `ubuntu-24.04`.
- `test_every_job_installing_the_pinned_playwright_runs_on_an_image_it_supports` quét mọi workflow: job nào chạy
  `python -m playwright install` phải ở `ubuntu-24.04`. Luật ghim trên mẫu dựng sẵn; 4 đột biến đều đỏ (trả job `test`
  hoặc một workflow đo về `ubuntu-latest`, hỏng biểu thức dò, đảo điều kiện).
- Job Website của `vlm-ci.yml` dùng playwright npm 1.62.1, cài được trên 26.04, nên không thuộc luật này.
- Muốn bỏ ghim 24.04 thì nâng playwright ở MỌI chỗ ghim (job Chromium, job `test`, ba workflow đo) lên bản hỗ trợ 26.04
  cùng lúc.

Cùng lượt ấy, nhóm Chromium «khung, bảng thống kê và cầu» đỏ ở `apt-get update`: kho `packages.microsoft.com` trả 403
trên runner ấy. Hai nhóm Vietlott chạy cùng ảnh, cùng lúc, cùng lệnh cài và đều qua, nên đây là lỗi của runner, không
phải của thay đổi.

## Số đo

Đo trên máy phiên làm việc, Python 3.15, các bản thư viện đã ghim.

| Bộ kiểm | Trước | Sau |
| --- | --- | --- |
| VLA, điều kiện job `test` của CI (`UI_BROWSER_REQUIRED=1`, `TESTS_FORBID_SKIPS=1`, Chromium) | 4 553 đạt, 26 bỏ qua | 4 599 đạt, 0 bỏ qua (11 phút) |
| Sáu tệp trình duyệt, chạy riêng với Chromium | 1 đỏ (phép kiểm menu đã mục) | 254 đạt |
| Engine `vietlott/` | 1 bỏ qua vì thiếu DuckDB CLI | phép Parquet chạy; còn lại xgboost, lightgbm (job `ml` riêng chạy hai phép ấy) và curl_cffi (hỏng riêng trên máy này, CI chạy) |
| Cảnh báo setuptools khi `pip install -e vietlott` | 9 | 0 |

Số phép đạt tăng nhiều hơn 26 vì một phép «bỏ qua cả tệp» chỉ được đếm là một: hai tệp `test_evidence_browser.py`
và `test_pair_marking_browser.py` chứa 16 phép kiểm.

PyMuPDF ghim 1.28.2: bản 2.x kéo theo onnxruntime, chưa có bản dựng cho Python 3.15. Bản 1.28.2 in một cảnh báo
`typing.ByteString` (gỡ ở Python 3.17) khi nạp; cảnh báo ấy thuộc thư viện, không làm đỏ phép kiểm.
