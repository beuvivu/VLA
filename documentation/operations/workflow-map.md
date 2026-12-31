# Bản đồ workflow — mắt xích, thứ tự và điều kiện (01-11-2026, viết lại 31-12-2026)

Kho có 13 workflow. Hai chuỗi nối bằng lời gọi API: XSMB (`live-results.yml` → `update-data.yml`) và Vietlott
(`vlm-results.yml` → `vietlott-results.yml`). Các workflow còn lại đứng riêng. Tài liệu này nói chuỗi nào chạy khi nào, bước
nào chờ bước nào, và phép kiểm nào giữ cho mắt xích không gãy lặng lẽ. Bảng và sơ đồ ở cuối được DỰNG TỪ YAML bằng
`python3 scripts/ops/workflow_map.py --write`; `tests/repo/test_workflow_map.py` làm đỏ khi chúng lệch workflow thật. Giờ ghi
theo giờ Việt Nam (UTC+7); cron trong YAML là UTC.

- Lịch từng mốc và lý do: [`scheduling.md`](scheduling.md).
- Vì sao từ 28 workflow còn 13: [`../qa/2026-12-31-tinh-gon-workflow.md`](../qa/2026-12-31-tinh-gon-workflow.md).

## 1. Chuỗi XSMB hằng ngày

| Bước | Workflow | Việc làm | Bước kế |
|---|---|---|---|
| 1 | `live-results.yml`, mỗi giờ một lượt | Lượt tạo trong 14:08–18:08 chờ tới khung quay rồi thăm dò tới khi đủ 27 ô, ghi bản live. Lượt quá sớm, hoặc tới khi sổ chuẩn đã có kỳ hôm nay, thoát ngay | gọi `update-data.yml` với lý do `live_verified` |
| 2 | `update-data.yml`, do bước 1 gọi | Chốt, phân tích, xuất bản, đối soát: sáu job ở bảng dưới | — |
| ↺ | `update-data.yml`, tám mốc cách nhau 3 giờ | Lưới an toàn: xem còn thiếu gì; không thiếu thì thoát trước khi cài thư viện | — |

Sáu job của `update-data.yml`:

| Job | Chờ | Việc làm |
|---|---|---|
| `canonical` | — | Hỏi `scripts/ops/finalization_due.py`, chờ kỳ đích được xác minh, commit kết quả chuẩn |
| `publish-results` | `canonical` | Dựng ngay trang chủ, sổ kết quả, soi cầu vị trí rồi triển khai Pages; không commit |
| `update` | `canonical` | Pipeline đầy đủ, commit phân tích và trang |
| `reconcile` | `canonical`, `update` | Kiểm toán nghiêm ngặt, ghi ảnh chụp chuẩn lên nhánh `live`; không đè kỳ mới hơn |
| `deploy-pages` | `canonical`, `update`, `publish-results` | Triển khai bản đầy đủ |
| `verify-published-pages` | `update` | Phép kiểm bất biến của trang và `skill_monitor` |

Kỳ đích là kỳ gần nhất đã qua 18:35. Khi live gọi, hoặc khi sổ đã có kỳ hôm nay, kỳ đích là kỳ hôm nay. Mỗi lượt in một
lý do:

| Lý do | Khi nào | Chạy gì |
|---|---|---|
| `missing-draw` | sổ chưa có kỳ đích | đủ |
| `missing-forecast` | có kỳ đích, chưa có dự báo kỳ sau | đủ |
| `live-not-reconciled` | nhánh `live` chưa mang ảnh chụp chuẩn của kỳ cuối: lượt trước hỏng sau khi chốt | đủ |
| `forced-<lý do>` | chạy tay, đẩy mã, hoặc live gọi cho kỳ chưa chốt xong | đủ |
| `already-finalized` | live gọi lại cho kỳ đã chốt và đã có dự báo kỳ sau | chỉ `reconcile` và `deploy-pages` |
| `up-to-date` | lượt hẹn giờ mà không thiếu gì | không gì cả |

Nhóm `concurrency: daily-xsmb-pipeline` (không huỷ lượt đang chạy) giữ tối đa một lượt chạy và một lượt chờ; lượt chờ mới
thay lượt chờ cũ, nên kích hoạt trùng không chạy chồng. Trên trang Actions, lượt chờ bị thay hiện là `cancelled` với
**0 job**: đó không phải lỗi, cũng không mất việc, vì `update-data.yml` tự xác định việc cần làm từ dữ liệu trên `main`.
Đáng lo chỉ là lượt `cancelled` CÓ job đã chạy (job quá `timeout-minutes`).

## 2. Chuỗi Vietlott

| Bước | Workflow | Việc làm | Bước kế |
|---|---|---|---|
| 1 | `vlm-results.yml`, 48 mốc mỗi ngày | Job `due` đọc giờ hẹn mà lượt trước để lại (`vietlott/scripts/updates_due.py`, không cài gì); chưa sản phẩm nào tới giờ hẹn thì bỏ job `results`. Job `results` cập nhật mọi sản phẩm, chấm dự báo cũ, ghi dự báo kỳ sau, lưu sổ vào `main` qua `persist_site.py` | gọi `vietlott-results.yml` chỉ khi vừa commit dữ liệu mới |
| 2 | `vietlott-results.yml`, khi bước 1 gọi, khi đẩy mã, và một mốc 21:25 | Dựng 8 trang Vietlott từ trạng thái engine (chỉ đọc cache). Chỉ commit khi NỘI DUNG đổi (`scripts/web/stamp_only_change.py`), rồi triển khai Pages | — |

Lượt `results` hỏng hoặc bị huỷ thì bỏ mọi giờ hẹn trước khi lưu trạng thái, nên mốc kế tiếp chạy thật. Không có bước ấy,
các lượt xanh vì «chưa tới giờ hẹn» cắt mất chuỗi đỏ mà `overdue-alarm.yml` đếm.

## 3. Kết quả miền Trung, miền Nam

`regional-results.yml` có 24 dòng cron, mỗi giờ một lượt (`51 H * * *`). Job `due` bỏ lượt hẹn giờ khi cả XSMT lẫn XSMN
đã có ngày đích (`core.regional_domain.required_date`: trước 18:00 giờ VN là hôm qua, sau đó là hôm nay). Lượt còn
lại tự dựng trang, commit và triển khai Pages; không chuỗi nào chờ nó.

## 4. Cổng chất lượng, việc định kỳ và công cụ tay

- Mỗi push/PR chạy `ci.yml` (bộ kiểm VLA, trình duyệt, bốn kịch bản chốt phát hành) và `codeql.yml`.
  Thay đổi trong `vietlott/` chạy thêm `vlm-ci.yml`, kiểm Python sàn 3.11 lẫn bản đang chạy.
- `weekly-checks.yml` mỗi thứ Hai: đo tốc độ tăng của kho và đối chiếu mọi gói đã ghim với cơ sở lỗ hổng. Phần lỗ hổng
  chạy cả khi danh sách gói hay một workflow đổi.
- `overdue-alarm.yml` hai lượt mỗi ngày: đỏ khi một sổ kết quả quá hạn hoặc một workflow theo lịch hỏng kéo dài.
- `pages.yml` triển khai khi người đẩy `docs/`.
- Chỉ chạy tay: `diagnose-live-sources.yml` và `inspect-reference.yml` (đọc trang tham chiếu qua runner; đầu vào `tool`
  chọn một trong bảy bộ đọc của `scripts/reference/`).

## 5. Bất biến đã có phép kiểm

| Mắt xích | Hỏng thế nào nếu sai | Phép kiểm |
|---|---|---|
| Gọi API theo TÊN TỆP workflow | đổi tên tệp là đứt; tệp đích phải khai `workflow_dispatch` | `test_workflow_map.py` |
| Không vòng kích hoạt | hai workflow gọi nhau chạy mãi | `test_workflow_map.py` |
| `workflow_run` theo TÊN workflow nguồn (nay không workflow nào dùng) | gõ sai tên thì không bao giờ chạy, không báo lỗi | `test_workflow_map.py` |
| Hai cổng bỏ lượt (`finalization_due.py`, `updates_due.py`) | bỏ nhầm lượt có việc, hoặc chạy đủ khi không thiếu gì | `test_finalization_timing.py`, `test_vietlott_page_refresh.py`, `vietlott/tests/test_updates_due.py` |
| Phiên bản Python một nguồn (`.python-version`) | bước ghim tay trôi khỏi bản khác | `test_python_version.py` |
| Bản ghim `gói==x` viết thẳng trong workflow trùng `requirements*.txt` | bản cũ không có bánh xe cho Python mới, hỏng ở bước cài | `test_python_version.py` |
| Bộ lọc `paths:` trỏ tệp có thật | workflow thôi chạy lặng lẽ | `test_workflows.py` |
| Workflow cài đủ thư viện mà script của nó import | hỏng khi chạy thật | `test_workflows.py` |
| Điều kiện `if:` của các job hoàn tất | trang chủ chờ pipeline hoặc bỏ triển khai | `test_finalization_timing.py` |
| Khối `run:` là mã | lỗi hệ bát phân, vòng thử lại kẹt | `test_workflow_shell_behaviour.py` |

Nối hai workflow thì gọi API theo tên tệp, đừng dùng `workflow_run`. Sự kiện ấy không nổ sau một lượt do `GITHUB_TOKEN` gọi:
từ 24 đến 31-12-2026, 0/28 lượt `update-data.yml` được gọi qua API có lượt nối theo sau, còn lượt đẩy mã và hẹn giờ là
81/81. Lượt chốt kỳ mỗi tối là lượt được gọi, nên đúng nó không mở được workflow nào nối theo cách ấy.

## 6. Sơ đồ và bảng (dựng tự động)

Mũi tên chấm: gọi API theo tên tệp. Workflow không nối với workflow nào chỉ hiện trong bảng.

<!-- workflow-map:start -->
```mermaid
flowchart LR
  vlm_results["vlm-results.yml"]
  vietlott_results["vietlott-results.yml"]
  update_data["update-data.yml"]
  live_results["live-results.yml"]
  live_results -. API .-> update_data
  vlm_results -. API .-> vietlott_results
```

| Workflow | Tên | Kích hoạt | Kích hoạt tiếp | Ghi `main` | Triển khai Pages |
| --- | --- | --- | --- | --- | --- |
| `ci.yml` | Kiểm thử liên tục | push; pull_request; workflow_dispatch | — | — | — |
| `codeql.yml` | CodeQL Advanced | cron `43 15 * * 4`; push; pull_request | — | — | — |
| `diagnose-live-sources.yml` | Chẩn đoán nguồn live | workflow_dispatch | — | — | — |
| `inspect-reference.yml` | Đọc trang tham chiếu | workflow_dispatch | — | — | — |
| `live-results.yml` | Kết quả XSMB gần thời gian thực | 24 dòng cron: phút 23 của mọi giờ; workflow_dispatch | `update-data.yml` (API) | có | — |
| `overdue-alarm.yml` | Báo động sổ quá hạn và workflow hỏng kéo dài | cron `23 0 * * *`, `23 12 * * *`; workflow_dispatch | — | — | — |
| `pages.yml` | Triển khai GitHub Pages | push (2 bộ lọc đường dẫn); workflow_dispatch | — | — | có |
| `regional-results.yml` | Đồng bộ XSMT và XSMN | 24 dòng cron: phút 51 của mọi giờ; push (11 bộ lọc đường dẫn); workflow_dispatch | — | có | có |
| `update-data.yml` | Hoàn tất XSMB, thống kê và AI/ML | 8 dòng cron: phút 41 của giờ 2, 5, 8, 11, 14, 17, 20, 23 (UTC); push (6 bộ lọc đường dẫn); workflow_dispatch | — | có | có |
| `vietlott-results.yml` | Trang Vietlott (dựng từ engine) | cron `25 14 * * *`; push (12 bộ lọc đường dẫn); workflow_dispatch | — | có | có |
| `vlm-ci.yml` | VLM · Kiểm thử engine Vietlott | push (6 bộ lọc đường dẫn); pull_request; workflow_dispatch | — | — | — |
| `vlm-results.yml` | VLM · Tự cập nhật kết quả từng sản phẩm Vietlott | 48 dòng cron: phút 13 và 43 của mọi giờ; push (10 bộ lọc đường dẫn); workflow_dispatch | `vietlott-results.yml` (API) | có | — |
| `weekly-checks.yml` | Kiểm hằng tuần · lỗ hổng thư viện và dung lượng kho | cron `17 3 * * 1`; push (6 bộ lọc đường dẫn); workflow_dispatch | — | — | — |
<!-- workflow-map:end -->
