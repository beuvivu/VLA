# Nhật ký thay đổi

## Chưa phát hành — phụ thuộc chỉ khai ở `pyproject.toml` (01-01-2027)

- **Đóng gói.** Bỏ `requirements.txt` và `requirements-dev.txt`, bản chép của `pyproject.toml` mà không lệnh cài nào dùng. Dependabot chỉ
  sửa bản chép nên mọi PR nâng thư viện của engine đều đỏ. Cài như cũ: `pip install -e ".[dev,crawler]"`
  (`documentation/qa/2027-01-01-mot-noi-khai-phien-ban.md` ở gốc kho).

## Chưa phát hành — Bingo18 có lại kỳ mới, khởi động nhanh, chỉ đỏ khi hỏng thật (31-12-2026)

- **Bingo18.** Nguồn `mirror_ordered` ghép ba mặt của bản sao với thứ tự quay của kho thứ hai; kỳ chỉ có ở một nơi, hay hai
  nơi khác nhau, thì không nhập. Kỳ không nơi nào còn thứ tự được bỏ qua và ghi vào `continuity.order_lost_gaps`
  (`documentation/qa/2026-12-26-bingo18-mat-thu-tu-quay.md` ở gốc kho).
- **Keno.** Lượt không có kỳ mới đọc bản sao một lần và chỉ đọc phần cuối của kho thứ hai (`nhanaz_live` từ 68 giây còn dưới
  1 giây). Kỳ đến từ kho thứ hai được chờ 13 giờ như bản sao, vì kho ấy chỉ tải 2–7 lần mỗi ngày.
- **Khởi động.** `replay_results` đọc bảng giải một lần cho mỗi trò thay vì một lần cho mỗi dòng nhật ký (khoảng 100 giây
  mỗi lần chạy lệnh), và chỉ ghi bảng giải còn thiếu.
- **Mã thoát của `vlm-update --once`.** 0 là mọi sản phẩm ổn, 3 là còn chờ nguồn (nguồn lỗi, chưa đăng, chậm lịch), 1 là mã
  hỏng. Trước đó cả hai loại sau đều là 1, nên workflow đỏ cả khi chỉ có một nguồn trễ. Lượt vừa có kỳ mới vừa báo nguồn lỗi
  nay vẫn học các kỳ mới ấy.
- **Giờ hẹn.** Ngoài cửa sổ quay mỗi sản phẩm hẹn lại sau 2 giờ thay vì 1 giờ, và lời hẹn dừng ở đúng lúc cửa sổ mở hay kỳ
  đến hạn (`schedule.next_poll`): đổi nhịp không bao giờ làm ngủ qua giờ quay. Keno và Bingo18 theo nhịp ấy khi kỳ cuối đến
  từ nguồn cập nhật theo mẻ. Nguồn hỏng ngoài cửa sổ được hỏi lại thưa dần tới 2 giờ thay vì mỗi 5 phút.
- **Cổng của `vlm-results.yml`.** `scripts/updates_due.py` đọc giờ hẹn mà lượt trước để lại và bỏ lượt hẹn giờ khi chưa sản
  phẩm nào tới giờ. Lượt hỏng thì bỏ mọi giờ hẹn, nên mốc kế tiếp chạy thật. `persist_site.py persist` ghi `committed` vào
  `GITHUB_OUTPUT`; workflow chỉ gọi dựng trang khi vừa commit.
- **`vlm-update.yml` đã gỡ.** Từ 09-12, khi `vlm-results.yml` có đủ 48 mốc, 5/44 lượt của nó ghi được dữ liệu, và mọi dòng là
  kỳ quay từ `mirror`, `xskt`, `nhanaz_live`: đúng các nguồn `vlm-results.yml` đọc.
- **Sổ dự báo.** Hai lần ghi cùng một dự báo chỉ khác nhiễu làm tròn giữa các CPU không còn thành hai dòng
  (`engine._same_issue`). Trong 323 kỳ đích của sổ có 187 kỳ bị ghi lặp; dòng cũ giữ nguyên, bảng thành tích vốn đếm một phiếu
  mỗi giờ quay.

## Chưa phát hành — lịch nghỉ Tết (24-12-2026)

- **`draws_on`.** Mega, Power, Max 3D và Max 3D Pro nghỉ ngày cuối năm âm lịch và mùng 1 Tết, đúng như thế ở mọi Tết 2017–2026
  của kỳ đã lưu; Lotto 5/35, Keno, Bingo18 vẫn quay. Trước đó engine coi hai ngày ấy là ngày quay: dự báo ghi trước Tết nhắm
  vào một kỳ không tồn tại nên không bao giờ được chấm và để lại cảnh báo vĩnh viễn trong checkpoint, kỳ đầu năm không có
  dự báo, và `vlm-update --once` thoát mã lỗi mỗi 30 phút cho tới kỳ đầu năm.
- `target_draw_time`, `latest_completed_slot`, `poll_interval` và báo cáo khoảng hở cùng hỏi `draws_on`
  (`tests/test_tet_closure.py`; `documentation/qa/2026-12-23-san-sang-tet-2027.md` ở gốc kho).

## Chưa phát hành — pydantic-settings 2.16.4, PyYAML 6.0.5 (22-12-2026)

- **Phụ thuộc:** `pydantic-settings>=2.16.4`, `pyyaml>=6.0.5` (dev), sửa cùng lúc ở `requirements*.txt` và `pyproject.toml`;
  thay hai PR Dependabot chỉ sửa tệp txt. Cận `scikit-learn>=1.4` GIỮ NGUYÊN: scikit-learn 1.10 cần Python ≥ 3.12 mà sàn
  `requires-python` của engine là 3.11, nên `ml_models.gcn` vẫn dùng `C=0.1` (1.10 báo `FutureWarning`, `C` bị gỡ ở 1.14).
  Bộ kiểm trên scikit-learn 1.10: 1 024 qua, 3 bỏ qua (`documentation/qa/2026-12-22-nang-scikit-learn-1-10.md` ở gốc kho).

## Chưa phát hành — giấy phép SPDX, phép kiểm Parquet chạy trên CI (16-12-2026)

- **Đóng gói.** `license = "MIT"` (biểu thức SPDX) kèm `license-files = ["LICENSE"]`, bỏ phân loại
  `License :: OSI Approved :: MIT License`, `setuptools>=77`. setuptools báo bảng `project.license` và phân loại giấy phép
  thôi được nhận khi dựng gói sau 18-02-2027; mỗi lần `pip install -e vietlott` trên runner in 9 cảnh báo ấy, nay 0. Wheel
  dựng ra mang `License-Expression: MIT` và tệp `LICENSE` (`tests/test_packaging.py`).
- **Kiểm thử.** `test_v130_snapshot_import` ghi Parquet mẫu bằng gói `duckdb` (phụ thuộc chính) thay cho chương trình
  DuckDB CLI: runner không có chương trình ấy nên phép kiểm bị bỏ qua ở mọi lượt CI
  (`documentation/qa/2026-12-16-phep-kiem-bi-bo-qua.md` ở gốc kho).

## Chưa phát hành — cận dưới phụ thuộc theo bản đang chạy (15-12-2026)

- **Phụ thuộc:** `pydantic>=2.14.4,<3`, `sqlalchemy>=2.1.10,<3`, `duckdb>=2.0.1`, `mypy>=2.4.1` (dev), sửa cùng lúc ở
  `requirements*.txt` và `pyproject.toml`; thay bốn PR Dependabot chỉ sửa tệp txt. CI vốn đã cài các bản này qua khoảng
  `>=`; riêng duckdb thì cận mới còn chặn một bản 1.x mở tệp `vietlott.duckdb` mà 2.0 đã ghi. Bộ kiểm: 1 015 qua, 4 bỏ
  qua, như trước khi nâng (`documentation/qa/2026-12-15-nang-phien-ban-thu-vien.md` ở gốc kho).

## Chưa phát hành — ân hạn đăng kết quả 90 phút (15-12-2026)

- **`publication_pending`.** Thiếu đúng kỳ vừa đến hạn thì chưa phải «chậm lịch» cho tới giờ chốt + 90 phút
  (`vlm.updates.schedule.PUBLICATION_GRACE`); runner vẫn thăm dò lại sau 5 phút, CLI không thoát mã lỗi. Thiếu kỳ cũ
  hơn hoặc quá ân hạn vẫn là `behind_schedule`. Phát lại trên 41 lượt buổi tối 28-11 → 15-12-2026: lượt đỏ từ 21 còn
  11, cả 11 là sự cố thật (Max 3D Pro và Lotto 03-12 trễ cả đêm, sổ Mega lệch mã kỳ 11 → 12-12).

## Chưa phát hành — Vietlott là mã của VLA, gỡ phần phát hành riêng (25-11-2026)

- Kho VLM đã bỏ hẳn; mã Vietlott là một phần của VLA. Gỡ `vlm-release.yml` (phát hành bằng tag `vlm-v…`, chưa từng
  chạy), `vlm-installer.yml` (chạy bộ cài mỗi tuần trên Linux, macOS, Windows) và ba bộ cài `install.sh`, `install.ps1`,
  `install.cmd`. `paths.project_root` thôi đọc `<venv>/vietlott_home.txt` (chỉ bộ cài ghi tệp ấy). `make install` / `make dev`
  cài bằng pip; `docs/INSTALL.md` viết lại cho cách cài trong kho VLA.

## Chưa phát hành — học chuyển giao Max 3D ↔ Max 3D Pro, chạy bóng (25-11-2026)

- **`vlm.forecast.transfer`.** Max 3D và Max 3D Pro cùng lệch chữ số 6 ở hàng đơn vị. Mỗi sản phẩm nay có thêm một luật
  chạy bóng: hỗn hợp chia sẻ cố định (tốc độ chuyển của engine) giữa luật riêng của engine và cùng `Component` học kỳ của
  cả hai sản phẩm theo ngày. Hồi cứu: Max 3D +2,92 log10 so với luật riêng (z = 3,15), Max 3D Pro −0,02.
  Không đổi luật, checkpoint, e-value hay vé công bố. `python -m vlm.forecast.transfer` ghi `data/forecast/transfer.json`
  và sổ tiến cứu chỉ nối thêm `data/forecast/transfer-ledger.jsonl` (chấm kỳ sau 25-11-2026); `vlm-results.yml` chạy nó
  mỗi lượt và `persist_site.FILES` commit hai tệp ấy (`tests/test_vlm_transfer.py`).
- **Rà soát sau khi gộp (25-11-2026).** Dòng sổ tiến cứu chỉ ghi khi kỳ của mọi sản phẩm đã đủ tới ngày ấy
  (`final_through`). Mỗi dòng mang dấu vân tay hành vi của engine; engine đổi thì sổ ngừng ghi. `eligible` cần sổ khớp.
  Ghi tệp qua `write_text_atomic`. Luật chấm không đổi (`VERSION` 1).

## Chưa phát hành — nguồn không được sửa kỳ đã lưu (05 → 15-11-2026)

- **Max 3D / 3D Pro / 4D (05-11-2026).** Bản sao và kho canonical trả cả lịch sử, và `ProductSyncPipeline.run`
  ghi đè lặng lẽ mọi kỳ trùng mã. Nay `auto` bỏ nguồn mâu thuẫn và hỏi nguồn kế tiếp; chọn đích danh một nguồn thì
  chỉ bỏ kỳ mâu thuẫn (`tests/test_product_sync_conflicts.py`).
- **Mega / Power / Lotto (15-11-2026).** `SyncPipeline.run` với `--full` (CLI) hay `full_refresh` (API) đưa cả
  lịch sử của BẤT KỲ nguồn nào vào upsert, nên bản sao hay kho lưu trữ đăng sai một kỳ cũ là ghi đè kỳ ấy, và
  `sync_matrix` ghi bản sai vào journal như một bản sửa. Nay kỳ có kết quả (ngày, bộ số, số đặc biệt) khác bản đã
  lưu bị giữ lại, trừ khi tải lại toàn bộ từ vietlott.vn chính thức; mã kỳ ghi vào `SyncReport.conflicting_ids`.
  Quyền sửa xét theo nhãn `source` của từng kỳ, vì `auto` ghép kỳ của nhiều nguồn vào một lô. Lượt thường cũng được
  canh: nguồn trả kỳ không mới hơn cursor là trái hợp đồng `since_id`, không phải quyền sửa.
- **xskt tự mâu thuẫn ở kỳ đã lưu (15-12-2026).** Sau đợt đánh số sai 04-12, trang Mega của xskt đưa hai bảng khác
  nhau cùng mã #1600, và `parse_page` loại CẢ trang. Từ 06-12 Mega chỉ còn kho cộng đồng làm dự phòng: kỳ 13-12 về lúc
  20:35. Nay mâu thuẫn ở kỳ không mới hơn `since_id` chỉ ghi vào `rejected`; mâu thuẫn ở kỳ cần lấy (hay khi không có
  cursor) vẫn làm nguồn hỏng. Kỳ mới vẫn qua luật lịch quay và bước giữ kỳ đã lưu (`tests/test_xskt_source.py`).

## Chưa phát hành — Keno/Bingo18 đồng bộ lại, Python 3.15 (01-11-2026)

- **Cổng hồ sơ kiểm chứng cho bản sao Keno/Bingo18 (`ProductSyncPipeline._vet_fast_mirror`).**
  - Từ 19-10-2026 vietlott.vn trả thử thách Cloudflare cho runner. Kho NhanAZ chỉ còn đăng lại kết quả từ
    trang thứ cấp (`pending`), nên hai sản phẩm đứng ở kỳ 299797 / 191942 suốt 13 ngày.
  - Bản sao `vietvudanh/vietlott-data` nay được nhập khi, đo lại mỗi lượt:
    - trùng tuyệt đối ≥ 10 000 kỳ seed có xuất xứ chính thức mà nó chồng lên;
    - trùng tuyệt đối ≥ 50 kỳ "trang đăng lại" độc lập của kho NhanAZ (nguồn thu thập khác);
    - một kỳ lệch ở bất kỳ phép so nào thì loại cả bản sao lượt ấy.
  - Đo 01-11-2026:
    - Keno: 86 272 kỳ chính thức và 1 509 kỳ đối chiếu, 0 lệch; tiến tới #301336;
    - Bingo18: 92 759 và 1 558, 0 lệch; tiến tới #193999.
  - `ArchiveDraws.secondary` giữ kỳ bị loại chỉ vì xuất xứ, để làm phép đối chiếu; chúng không bao giờ được nhập.
- **Sửa sau lượt production thứ hai (01-11-2026).**
  - Cửa sổ đối chiếu của cổng nay neo theo ngày mới nhất của BẢN SAO (31 ngày), không theo ngày của kho.
    Sau lần nhập đầu, phần kho NhanAZ tải theo ngày của kho chỉ còn kỳ mới hơn bản sao, nên phép đối chiếu
    ra 0 và cổng từ chối mọi lượt sau.
  - Kỳ đăng lại của NhanAZ mới hơn bản sao là "chờ xác minh" (`continuity.awaiting_verification`), không phải
    lỗi. Kỳ bị chặn vì lý do khác vẫn là lỗi.
    - Chỉ kỳ qua được phép kiểm luật trò chơi của engine (`parse_fast_rows`) mới được miễn. `validation_status=valid`
      là lời tự khai của kho cộng đồng: kỳ ngoài luật hoặc hai kết quả cho một mã vẫn là lỗi.
  - `not_advancing` của Keno/Bingo18 theo nhịp của nguồn vừa làm kho tiến (`last_advance_source`). Bản sao cập
    nhật ~00:00 và ~12:00 UTC, nên ân hạn 13 giờ (`runner.MIRROR_GRACE`); nguồn khác giữ 20 phút.
    - Nguồn ấy là nguồn của kỳ có mã LỚN NHẤT vừa nhận (`ProductSyncReport.latest_source`), so bằng đúng
      `'mirror'`. `source_used` ghép mọi nguồn có góp dòng, nên dò chuỗi con cho NhanAZ ân hạn 13 giờ khi bản
      sao chỉ lấp kỳ cũ.
    - Ân hạn đo từ lần tiến THẬT, không từ 06:00. Luật theo ngày theo cùng nhịp: trong ân hạn, kho mang ngày
      hôm qua là "đang chờ" (`date_only`); quá 13 giờ là `behind_schedule`. Lượt ~07:00 bị lỡ được báo lúc
      ~08:00, không phải ~19:00.
  - Bảng tóm tắt của `vlm-results.yml` in thêm loại lỗi, chỉ từ một danh sách nhãn cố định.
  - Đo trên dữ liệu thật từ trạng thái sau gộp: thoát 0, đối chiếu 1 509 / 1 558 kỳ, 0 lệch; 18 kỳ chờ xác minh.
- **`data/seed/known_gaps.json`:** 2 khoảng mã kỳ Keno và 20 khoảng Bingo18 đã kiểm là không có ở seed, bản sao
  lẫn kho NhanAZ.
  - Khoảng hở nằm trọn trong sổ không còn là lỗi đồng bộ, nên workflow thôi đỏ mãi vì thứ không nguồn nào lấp được.
  - Không phải thông báo loại kỳ, không có số nào được suy ra. Khoảng hở mới hoặc chỉ trùng một phần vẫn là lỗi.
- **Bản tóm tắt đa tác tử không còn ghi lại khi chỉ đổi `generated_at`.** `multi-agent-summary.json` được commit
  vào kho; tuần 25-10 → 01-11-2026 có 32/113 commit chạm tệp chỉ mang mỗi dấu giờ mới. Nay cùng nội dung thì
  giữ nguyên tệp (và dấu giờ của lần đổi thật). Trang không in dấu giờ ấy.
- **Phụ thuộc:** cận dưới theo bản CI đang cài (`pydantic-settings>=2.16.0`, `duckdb>=1.5.6`,
  `uvicorn[standard]>=0.54.0`, `mypy>=2.4.0`); `requirements*.txt` và `pyproject.toml` bị buộc khớp từng dòng
  (`test_requirements_files_say_the_same_as_pyproject`): dependabot chỉ sửa tệp txt.
- **Challenger mẫu hình (PR #190, 24-10-2026) ghép với main, mặc định TẮT.** Bốn chuyên gia `bayes_short`,
  `bayes_long`, `markov_repeat`, `gap_hazard` bật bằng `--patterns` / `VQE_ML_PATTERNS=true`.
  - Cùng checkpoint version 5 với chuyên gia hỗn hợp Bayes. Khoá `patterns` là tuỳ chọn, nên checkpoint production
    nạp nguyên vẹn. Thứ tự chuyên gia là cơ sở → bayes → mẫu hình.
  - Đo lại: tắt thì trùng `main` từng bit (7 sản phẩm × 200 kỳ); bật thì không cải thiện (q = 0,99).
    Xem `reports/vlm/pattern-learning-2026-11-01/`.
- **Python 3.15:** Docker `python:3.15-slim`; bộ cài ưu tiên 3.15 (vẫn nhận 3.11+); ma trận CI 3.11 (sàn) + 3.15.
  Phép kiểm `test_vlm_hit_benchmark` dùng bước `np.timedelta64(3, 'D')`: numpy sắp cấm bước số nguyên cho ngày.

## Chưa phát hành — hỗn hợp Bayes cho bộ chữ số, số đặc biệt Lotto theo vé (31-10-2026)

- **Chuyên gia `bayes_mixture` trong bộ ML (`vlm.forecast.bayes_expert`), chỉ cho thành phần chữ số.**
  - Là luật hậu nghiệm của hỗn hợp Bayes chia sẻ cố định của `vietlott_engine.forecast`, chạy trên đúng
    các kỳ bộ ML học, chấm trước – học sau.
  - Max 3D lệch thật ở hàng đơn vị: chữ số 6 chiếm 10,6–11,3% ở cả sáu giai đoạn 2019 → 2026. Bộ ML cũ
    không học được độ lệch ấy.
  - Log-score so với quay công bằng trên 1 000 kỳ cuối:
    - Max 3D: −0,158 → +0,771 log10;
    - Max 3D Pro: −0,161 → +0,641 log10;
    - Max 4D, Bingo18, số đặc biệt Lotto: không kém đi.
  - Checkpoint ML lên version 5. Sản phẩm có thành phần chữ số học lại; Mega, Power, Keno vẫn nạp
    checkpoint 3/4.
- **`ticket_rule = coverage-v2`:** vé Lotto 5/35 thứ j mang số đặc biệt hạng j
  (`distribution.coverage_specials`), chấm đúng từng vé.
  - "Ít nhất một vé trúng giải" tăng từ 14,7% lên 45,7% (`dashboard.prize_coverage`, chính xác, đọc
    điều kiện trúng từ bảng giải). Xác suất và kỳ vọng của từng vé không đổi.
  - Lần ghi `coverage-v1` giữ số đặc biệt chung.
- **Phép kiểm dòng "tương lai"** dựng ngày từ ngày Việt Nam như engine. Bản cũ dùng `date.today()` của máy
  (UTC) nên đỏ từ 17:00 đến 24:00 UTC.

## Chưa phát hành — kiểm toán định lượng (19-10-2026)

- **`vlm.multi_agent.models.SubsetDistribution` nhanh hơn 4–9 lần, kết quả không đổi một bit.**
  - Chiều xuôi của quy hoạch động tính mỗi hàng bằng một lời gọi `np.logaddexp` theo cột.
  - Xác suất rẽ nhánh của chiều ngược tính một lần cho cả ma trận n × k.
  - Phần lan khối lượng giữ đúng thứ tự cộng cũ.
  - Phép kiểm so `_dp` và biên với bản vô hướng cũ bằng `assert_array_equal` trên 49 ca, kể cả
    logit ±1e308 và k = n.
  - Báo cáo: `../documentation/qa/2026-10-19-kiem-toan-dinh-luong.md`.

## Chưa phát hành — vé công bố rời nhau, nguồn kết quả nhanh (15-10-2026)

- **Vé công bố:** lần ghi mới mang `ticket_rule = coverage-v1`; bảng điều khiển dựng năm vé rời nhau từ luật đã ghi (`distribution.coverage_tickets`) kèm mốc chính xác "ít nhất một vé ≥ 2/≥ 3 số" (`dashboard.coverage_summary`). Mega 30,6% → 70,9%, Power 22,2% → 53,7% với cùng năm vé; xác suất từng vé không đổi. Lần ghi cũ giữ `Law.top`.
- **Nguồn `xskt`** cho Mega/Power/Lotto (`crawler/sources/xskt.py`), đứng sau bản sao NhanAZ trong `fallback_order`; trang không đọc được báo lỗi để chuỗi hỏi nguồn sau. Chuỗi sản phẩm (Max 3D, Keno…) bỏ qua nó.

## Chưa phát hành — kiểm chứng xác suất và số khớp H (13-10-2026)

- **Sửa đặc trưng ML:** `pair_link`/`triple_link` không còn gộp tần suất của chính số ấy (đường chéo); checkpoint ML lên version 3, bản cũ được học lại.
- **Sửa chấm benchmark ML:** `evaluate_series` chấm đúng vé công bố (bộ đầu của `Law.top(PUBLISHED_TOP_N)`, cùng lệnh gọi với bảng điều khiển) thay vì sáu số biên cao nhất.
- **`vlm.forecast.hits`:** phân bố H của vé chốt trước kỳ quay so với siêu bội, Clopper–Pearson, p nhị thức chính xác, phân tích công suất, danh mục nhiều vé có mốc "ít nhất một vé" tính chính xác theo vùng giao của các vé (Monte Carlo chỉ dự phòng, kẹp vào cận Bonferroni bậc hai chính xác; phép kiểm của kỳ ấy dùng cận trên chính xác) và p e-process luôn hợp lệ khi danh mục học lại theo kết quả; `--render-only` từ chối artifact của giao thức khác.
- **`vlm.forecast.challengers`, `vlm.forecast.hit_benchmark`, `scripts/hit_benchmark.py`:** giao thức walk-forward đăng ký trước (dev/validation/test), challenger co về công bằng và conditional logit trên đặc trưng nhân quả, ablation theo nhóm, hiệu chuẩn nhiệt độ, luật đề bạt năm điều kiện, artifact có provenance. Báo cáo: `reports/VLM_HIT_BENCHMARK_2026-10-13.md`; tài liệu: `docs/VLM_HIT_BENCHMARK.md`.

## 4.0.0 — repo riêng, bộ cài hoàn chỉnh

Tách khỏi VLA thành repo độc lập.

- **Gói Python `vietlott_engine`** (bố cục `src/`, `pip install -e .`, lệnh `vietlott`). Thay cho package `src` cũ (trùng tên với VLA). Mã gọi `from src.… import …` cần đổi thành `from vietlott_engine.… import …`; `python -m src.cli …` thành `vietlott …`.
- **Bộ cài:** `install.cmd` / `install.ps1` cho Windows (PowerShell 5.1 trở lên, tự tìm Python qua `py` và thư mục cài mặc định, tùy chọn cài Python bằng winget, cài gói ở chế độ thường để an toàn với tên thư mục có dấu) và `install.sh` cho Linux / macOS (cài editable). Bộ cài tạo `.venv` (tạo lại nếu hỏng), cài gói, tạo `.env`, nạp dữ liệu, học bộ dự báo, tạo lệnh tắt `vietlott(.cmd)`, ghi thư mục dự án vào `.venv/vietlott_home.txt` và kiểm tra. Chạy lại an toàn.
- **`vietlott init`, `vietlott doctor`, `vietlott --version`.** Lệnh tự chuyển về thư mục dự án (`VQE_HOME` để chỉ định), tự đưa đầu ra về UTF-8 trên Windows và báo lỗi một dòng dễ đọc (`VQE_DEBUG=1` để xem chi tiết).
- **Sổ dự báo theo lịch quay chính thức.** Chỉ ghi khi kỳ được dự báo chưa quay. Keno/Bingo18 chỉ ghi trong khoảng 22:15–05:55 và khi ngày dữ liệu đã đủ kỳ. `--force-record` ghi nhưng không tính vào thành tích. API `?record=true` theo cùng quy tắc. Max 4D (đã ngừng) không có kỳ tới.
- **GitHub Actions:** CI (test trên Linux và Windows), `installer.yml` (chạy bộ cài trên Linux / macOS / Windows khi bộ cài đổi và mỗi tuần); `update.yml` chạy 2 lần/ngày: đồng bộ, học kỳ mới, ghi sổ dự báo vào repo (trước bước dựng trang, để trang lỗi cũng không mất sổ), rồi đăng trang GitHub Pages kèm JSON cho VLA / trang khác; `release.yml` phát hành bằng tag; Dependabot.
- **Hai sổ dự báo tách nhau:** máy cài bằng bộ cài ghi vào `data/local/forecast/` (đặt trong `.env`, không theo dõi bằng git); GitHub Actions ghi sổ công khai `data/forecast/ledger.jsonl` và commit vào repo. Chạy trên máy không làm đổi tệp nào của repo, nên `git pull` / GitHub Desktop không xung đột với các commit tự động.
- **`scripts/build_site.py`:** trang tĩnh tiếng Việt (sáng / tối, điện thoại) và `data/*.json`.
- Docker: Python 3.12, cài gói thay vì chép mã; các script báo cáo đọc `VQE_PRODUCT_SEED_DIR`.

## 3.5.0 — dự báo tự học có kiểm chứng

Hỗn hợp Bayes fixed-share của các chuyên gia cho cả 8 sản phẩm, có e-value hợp lệ ở mọi thời điểm và sổ dự báo. Trên dữ liệu thật, chỉ thấy tín hiệu ở chữ số 6 hàng đơn vị của Max 3D / Max 3D Pro. README mục 1.9.

## 3.4.0 — vietlott.vn có Cloudflare

Nhận ra thử thách Cloudflare và dừng, không vượt. Nhập trang hoặc HAR do người dùng tự lưu, có đối chiếu (`products import-pages`). Danh sách trang nên kiểm. README mục 1.8.

## 3.3.0 — nguồn dự phòng

Chuỗi `--source auto` (vietlott.vn → kho cộng đồng → bản sao → snapshot 1.3.0); Keno 297 nghìn kỳ; Max 4D; danh sách kỳ không xác nhận. README mục 1.7.

## 3.0 – 3.2

Dữ liệu giải thưởng chính thức, hiệu chỉnh hành vi người chơi, chơi bao, toàn bộ sản phẩm Vietlott, cơ chế hai pha của Jackpot Lotto 5/35. README mục 1.4–1.6.

## 1.x – 2.x

Kiểm định ngẫu nhiên, Bayes/Markov/GCN, EV chống trùng số, bao lô, backtest walk-forward, suy luận thống kê.
