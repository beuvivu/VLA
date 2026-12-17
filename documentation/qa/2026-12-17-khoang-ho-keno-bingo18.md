# Keno và Bingo18 kẹt ở kỳ 16-12 vì một khoảng hở mã kỳ mới — 17-12-2026

## Triệu chứng

«VLM · Tự cập nhật kết quả từng sản phẩm Vietlott» (`vlm-results.yml`) đỏ ở mọi lượt, từ lượt 07:37 giờ VN ngày
17-12-2026 (27 lượt tới 20:43, lượt cuối 50066888107). Lượt 06:59 vẫn xanh, và cả hai lượt chạy trên cùng commit, nên
nguyên nhân nằm ở dữ liệu chứ không ở mã. Keno đứng ở kỳ #306803, Bingo18 ở kỳ #201303, cả hai là kỳ cuối ngày 16-12.
Bảng tóm tắt của lượt chạy ghi lỗi của hai sản phẩm là «khác».

## Nguyên nhân

Có hai lỗi chồng lên nhau.

1. **Khoảng hở mới ở biên chặn đồng bộ, và đăng ký nó cũng không gỡ được.**
   - Bản sao vietvudanh và kho NhanAZ đều nhảy thẳng từ kỳ cuối ngày 16-12 sang Keno #306810 và Bingo18 #201312. Kho
     NhanAZ lấy Keno từ xosovnm và Bingo18 từ xemnhanh. Seed của engine chỉ tới 02-10-2026.
   - Như vậy thiếu sáu kỳ Keno (#306804–#306809) và tám kỳ Bingo18 (#201304–#201311). Hai sản phẩm cùng mất đúng 48 phút
     đầu ngày: 6 × 8 phút và 8 × 6 phút.
   - Lịch thời gian trong kho NhanAZ khớp với lịch đánh số liền mạch theo khung giờ. Lúc 10:11 sáng 17-12 nguồn có tới
     #306832, tức 29 khung Keno tính từ #306804. Sáng 16-12, lúc 10:40 nguồn có 33 khung.
   - vietlott.vn trả trang thử thách Cloudflare cho runner, nên không kiểm được ở nguồn chính thức. Kho NhanAZ chưa có
     thông báo loại kỳ (`exclusions.csv`) nào cho ngày này. Ngày 02-04-2026 Vietlott có thông báo loại kỳ cho cả hai sản
     phẩm, và engine nhận nó qua `exclusions`.
   - `product_integrity.contiguous_results` chỉ nhận kỳ tới trước khoảng hở đầu tiên tính từ kỳ đã lưu. Mọi kỳ sau khoảng
     ấy bị giữ lại, nên đồng bộ đứng yên mãi.
   - Lối gỡ dự kiến là `vietlott/data/seed/known_gaps.json`: đăng ký khoảng mã kỳ đã kiểm là không có ở mọi nguồn, «để báo
     đồng bộ không đỏ mãi vì một khoảng hở không nguồn nào lấp được». Nhưng tệp ấy chỉ được đọc cho khoảng hở NẰM TRONG
     lịch sử. Khoảng hở ở biên vẫn chặn kể cả khi đã đăng ký, và vì không qua được biên nên nó không bao giờ thành khoảng
     hở lịch sử.

2. **Bộ chạy ghi lỗi bằng tên lớp, nên bảng tóm tắt không phân loại được.**
   - Khi báo cáo đồng bộ có lỗi, `vlm.updates.runner` ném `RuntimeError('Source did not return a usable result')` rồi ghi
     `error = type(exc).__name__`.
   - Thông điệp thật của engine (`missing verified draw ranges: [[306804, 306809]]`) không vào tệp trạng thái.
   - Bước «Tóm tắt trạng thái từng sản phẩm» phân loại lỗi bằng cách tìm các chuỗi ấy trong `error`, nên mọi lỗi đồng bộ
     đều hiện là «khác».
   - Các phép kiểm của bước tóm tắt (`tests/repo/test_vietlott_update_summary.py`) đưa vào chuỗi lỗi viết tay, nên không
     phép nào thấy bộ chạy chưa bao giờ ghi ra chuỗi như vậy.

## Sửa

- `contiguous_results(known, candidates, excluded, acknowledged)`:
  - Khoảng hở nằm TRỌN trong một khoảng đã đăng ký thì được đi qua ở biên, theo đúng luật đang áp cho khoảng hở lịch sử
    (`product_integrity.covered`). Khoảng hở chỉ trùng một phần vẫn chặn và vẫn đỏ.
  - Báo cáo liên tục thêm `crossed_known_gaps`, để lượt vượt khoảng hở ghi rõ đã vượt khoảng nào.
  - Từ lượt sau, khoảng ấy nằm trong `historical_missing_ranges` và được tính vào `acknowledged_gaps`.
  - Kỳ thuộc khoảng ấy mà về muộn vẫn được nhận, như mọi kỳ lấp khoảng hở lịch sử.
- `_run_fast` đọc `known_gaps.json` một lần và truyền nó cho cả hai lần gọi `contiguous_results` (trong vòng lặp nguồn và
  sau cùng).
- `known_gaps.json` đăng ký Keno #306804–#306809 và Bingo18 #201304–#201311. Mục `additions` ghi ngày kiểm, các tệp đã kiểm
  và điều kiện tìm thấy.
- `runner`: lỗi từ báo cáo đồng bộ đi qua `SourceResultError`.
  - Tệp trạng thái ghi chính thông điệp của engine, cắt ở `SOURCE_ERROR_CHARS` = 2 000 ký tự.
  - Ngoại lệ khác vẫn chỉ ghi tên lớp, vì thông điệp của chúng có thể mang bí mật (`secret proxy password` trong phép
    kiểm cũ).
  - Thông điệp của engine ghép từ lỗi từng nguồn, và các lỗi ấy vốn đã nằm trong `source_attempts` của cùng tệp. Tệp
    trạng thái không được xuất bản.

## Kiểm chứng

- Đã chạy `vlm-update --once` trên bản sao kho với đúng biến môi trường của workflow.
  - Trước khi sửa: Keno và Bingo18 đứng ở 16-12, `error: "RuntimeError"`, thoát mã 1.
  - Sau khi sửa: Keno lên #306900 và Bingo18 lên #201432 (17-12). Mọi sản phẩm `error: null`, `missing_ranges: []`, thoát
    mã 0.
  - Proxy của phiên chặn vietlott.vn và xskt.com.vn, giống trên runner.
- Phép kiểm mới:
  - `vietlott/tests/test_fast_mirror_gate.py::test_a_gap_at_the_frontier_is_crossed_only_once_it_is_registered_as_absent_everywhere`
    xét năm trường hợp: khoảng đúng, khoảng rộng hơn, hai khoảng chỉ trùng một phần, không đăng ký. Nó kiểm kỳ lưu được,
    `stale` của lượt đọc nguồn, `crossed_known_gaps`, lượt sau (khoảng hở lịch sử được ghi nhận) và kỳ về muộn được nhận.
  - `test_a_registered_gap_behind_an_unregistered_one_is_not_crossed`: khoảng đã đăng ký nằm sau một khoảng chưa đăng ký
    thì không được vượt.
  - `vietlott/tests/test_vlm_updates.py::test_a_failed_sync_report_is_recorded_with_its_own_message_but_an_exception_only_by_type`.
  - `tests/repo/test_vietlott_update_summary.py::test_summary_names_the_kind_of_error_the_updater_actually_records`: chạy
    bước tóm tắt của workflow trên tệp do `UpdateRunner` thật ghi ra, và đòi «thiếu kỳ».
- Tám đột biến, mỗi đột biến làm ít nhất một phép kiểm đỏ:
  - ghi lại tên lớp;
  - bỏ giới hạn độ dài;
  - bỏ lọc khoảng đã đăng ký;
  - nới «nằm trọn» thành «chạm nhau»;
  - không truyền khoảng đã đăng ký ở lần gọi cuối;
  - không truyền ở lần gọi trong vòng lặp (lượt đọc nguồn bị đánh dấu `stale` sai và `auto` thử nguồn thừa);
  - bỏ điều kiện «trước khoảng hở chặn» của `crossed_known_gaps`;
  - bỏ hẳn `crossed_known_gaps`.

## Còn lại

- Khoảng hở mới chưa đăng ký vẫn chặn và vẫn đỏ. Đăng ký là quyết định có kiểm, không tự động.
- Nếu Vietlott đăng thông báo loại kỳ cho sáng 17-12, `exclusions` nhận nó như ngày 02-04. Khoảng đã đăng ký không đổi gì
  ở đó.
