# Workflow miền ghi đè trang XSMB và làm hỏng lượt chốt kỳ — 18-12-2026

## Triệu chứng

Lượt «Hoàn tất XSMB, thống kê và AI/ML» 50286652557 đỏ ở job «Thống kê, AI/ML và mọi trang» (`update-data.yml`). Lượt này
do lệnh gọi `workflow_dispatch` lúc 18:33 giờ VN ngày 18-12-2026 khởi chạy. Commit «chore: finalize analytics 2026-12-18»
(268 tệp) không đẩy được:

    Dừng hợp nhất: xung đột không chỉ ở manifest: docs/assets/release.json, docs/dashboard.html, docs/do-tin-cay.html, docs/index.html

Kỳ 18-12 vẫn được chốt nhờ may. Bộ lập lịch ngoài gửi bốn lệnh gọi trong 40 giây. Hai lệnh bị huỷ trong hàng chờ. Lượt
50286759710 chờ cùng nhóm `daily-xsmb-pipeline`, chạy lại từ đầu sau lượt hỏng và commit 1afc556eb lúc 18:51. Lượt
`update-data.yml` đỏ trước đó là ngày 24-11.

## Nguyên nhân

`regional-results.yml` dựng hai trang miền rồi chạy `scripts/web/refresh_navigation.py`. Lệnh ấy bọc lại khung cho MỌI trang
trong `docs/`, và bước ghi `git add docs/*.html`. Bọc khung không chỉ thay khung: `page_output.write_page` chèn lại khối
bằng chứng `#app-evidence-data`. Khối này đọc số kỳ và ngày đầu, ngày cuối từ `data/xsmb.csv` (`evidence_catalog.facts`).

Diễn biến ngày 18-12 (giờ VN):

| Giờ | Việc |
|---|---|
| 18:33:25 | Lượt chốt kỳ 50286652557 bắt đầu. |
| 18:35:13 | Job `canonical` commit 1b5fdb7d1: `data/xsmb.csv` có kỳ 18-12. Trang XSMB vẫn là bản kỳ 17-12. |
| 18:39:22 | Lượt hẹn giờ 50287591226 của workflow miền bắt đầu trên 1b5fdb7d1. |
| 18:41:23 | Workflow miền commit 3eb12710c: 43 tệp. 31 tệp là trang XSMB, mỗi trang đổi 2 dòng của khối bằng chứng: «4 299 kỳ quay, 01-01-2015 → 17-12-2026» thành «4 300 kỳ quay, 01-01-2015 → 18-12-2026». |
| ~18:42 | Job `update` dựng 32 trang XSMB của kỳ 18-12 và đẩy. Đúng những dòng ấy đã đổi trên `main`, nên `push_generated_site` dừng. Nó chỉ tự gỡ xung đột ở `release.json`. |

Trong 15 commit gần nhất của workflow miền, chỉ commit này chạm trang XSMB. Các lượt khác chạy ngoài quãng giữa hai commit
của chuỗi XSMB, khi `xsmb.csv` và trang khớp nhau, nên bọc lại không đổi gì. Quãng ấy dài khoảng 10 phút mỗi tối. Từ 15-12,
workflow miền chạy mỗi giờ và lượt đầu sau 18:00 là lượt có dữ liệu mới, nên lượt ấy rơi vào quãng 18:00–19:00. Quãng ấy
chứa trọn cửa sổ chốt XSMB.

Dù không xung đột, bọc lại trong quãng ấy vẫn sai: commit 3eb12710c in «kỳ 18-12» vào khối bằng chứng của trang mà nội dung
còn là phân tích kỳ 17-12.

`refresh_navigation.py` còn dựng lại `ui.css` và chạy `extract_critical_css.py`. Ngày 28-11 → 09-12 chính bước này để lại
`critical_css_generated.py` bẩn và chặn mọi lượt đẩy của workflow miền
([`2026-12-09-dong-bo-mien-hong.md`](2026-12-09-dong-bo-mien-hong.md)). Workflow miền không cần bước ấy. Đổi khung hay
bảng màu thì người đổi chạy `refresh_navigation.py` trong chính PR (CLAUDE.md, mục «Khung ứng dụng»). Hai trang miền tự
mang khung hiện hành vì `build_regional_results.py` ghi qua `write_page`.

## Sửa

- Bước «Dựng trang từ kết quả đã thu thập» của `regional-results.yml` nay là:

      python src/pages/build_regional_results.py
      python3 src/web/site_assets.py --refresh docs --check

  Đây là cách `vietlott-results.yml` vẫn làm: dựng trang của mình, rồi chốt phiên bản tài nguyên và manifest. Tôi để
  nguyên `git add docs/*.html docs/assets` trong bước ghi. `push_generated_site` cũng stage cả gói, và cây phải sạch trước
  khi đẩy.
- Bộ lọc `paths:` bỏ `scripts/web/refresh_navigation.py` và `scripts/web/extract_critical_css.py` (workflow không gọi chúng
  nữa), thêm `src/web/site_assets.py`. Đây là luật «workflow chạy lại khi tệp nó gọi đổi» của đợt 09-12.
- `documentation/operations/source-refresh.md` sửa câu «Workflow cập nhật vùng cũng dùng chính lệnh này».

## Kiểm chứng

Tôi tái hiện trên một worktree ở đúng commit 1b5fdb7d1 (sổ chuẩn đã có kỳ 18-12, trang còn kỳ 17-12):

- Bước cũ chạy 21,8 giây và đổi 32 tệp: `release.json` và gần đủ mọi trang XSMB (`index`, `dashboard`, `do-tin-cay`,
  `live`, …).
- Bước mới chạy 5,6 giây và không đổi tệp nào.
- Thay bốn sổ miền bằng bản của 3eb12710c, bước mới chỉ đổi hai trang miền và `release.json`.

Phép kiểm trong `tests/repo/test_workflows.py`:

- `test_regional_workflow_builds_its_pages_and_seals_the_bundle_without_rewrapping_others` chạy khối `run:` với `python`
  và `python3` giả. Nó buộc đúng hai lệnh: dựng trang miền, rồi `site_assets.py --refresh docs --check`.
- `test_regional_build_leaves_xsmb_pages_alone_while_the_draw_ledger_is_ahead_of_them` chép `src`, `scripts`, `docs`,
  `data` vào thư mục tạm. Nó thêm một kỳ vào `xsmb.csv` và bỏ ngày cuối của `xsmt.csv`, rồi chạy THẬT khối `run:` lấy từ
  YAML. Phép kiểm buộc:
  - trang Miền Trung đổi;
  - mọi tệp đổi nằm trong {hai trang miền, `release.json`}.

  Sau đó nó bọc lại `index.html` và buộc trang ấy đổi. Bước này ghim chính tình huống: nếu `xsmb.csv` không còn chảy vào
  trang thì phép kiểm không còn thử được điều nó đặt tên.

Đột biến, mỗi lần một thay đổi:

| Đột biến | Kết quả |
|---|---|
| Đưa `python scripts/web/refresh_navigation.py` trở lại bước dựng | Hai phép đỏ. Phép hành vi liệt kê `bang-dac-biet.html`, `cap-lon-loto.html`, `dashboard.html`, … |
| Giữ bước mới, chèn thêm một lệnh `write_page` cho mọi `docs/*.html` | Phép hành vi đỏ, cùng danh sách. |
| Bỏ dòng thêm kỳ vào `xsmb.csv` của phép kiểm | Đỏ ở phép ghim: bọc lại `index.html` không đổi gì. |
| Bỏ dòng cắt `xsmt.csv` của phép kiểm | Đỏ: trang Miền Trung không đổi, tức bước dựng đã không chạy. |

Phép `test_regional_workflow_commits_html_and_its_refreshed_asset_bundle` (bước ghi) và các phép của
`test_pages_deploy_window.py`, `test_regional_results_schedule.py` vẫn xanh, không phải sửa.

## Còn lại

- Gộp PR này sẽ kích hoạt một lượt workflow miền (bộ lọc `paths:` có chính tệp workflow). Lượt ấy lùi 30 ngày. Sổ miền
  đã đủ nên lượt chỉ dựng lại hai trang miền.
- Chuỗi XSMB vẫn đẩy bằng `push_generated_site`, và nó chỉ tự gỡ xung đột ở `release.json`. Như vậy là đúng: mỗi workflow
  phải chỉ ghi trang của mình. Workflow mới ghi `docs/` phải theo cách của workflow miền và trang Vietlott: dựng trang
  riêng rồi chốt gói bằng `site_assets.py`. Đừng bọc lại cả site.
