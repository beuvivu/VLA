# VLA — Chỉ dẫn cho Claude

## Ngôn ngữ

Mọi trao đổi với chủ dự án bằng **tiếng Việt**.

## Mã nguồn không có chú thích — 27-11-2026

Theo chủ dự án: mã nguồn KHÔNG mang chú thích, docstring hay chỉ dẫn (Python, JS, CSS, workflow,
shell, cấu hình). Giải thích đặt trong `documentation/`, mô tả PR và lời nhắn commit. Chỉ giữ: `# noqa`
mà ruff còn cần, chỉ thị `eslint-disable`, dòng shebang, và mốc mà mã tìm theo chuỗi
(`<!-- SNAPSHOT:BEGIN -->` của `README.j2`). Lệnh không đọc `__doc__`
(`argparse.ArgumentParser()` không mô tả). `tests/repo/test_no_source_comments.py` canh.
Trình sinh ghi vào vùng ấy cũng phải sinh mã không chú thích, và tệp sinh phải trùng từng byte đầu ra của trình sinh
(`tests/web/test_theme_bootstrap.py`). Đợt gỡ 28-11 sửa `src/web/critical_css_generated.py` mà quên trình sinh: mỗi lượt
`regional-results.yml` để lại tệp bẩn và bước đẩy từ chối, nên sổ miền đứng yên 11 lượt
(`documentation/qa/2026-12-09-dong-bo-mien-hong.md`).

## Bảo mật — tuyệt đối

KHÔNG BAO GIỜ hỏi, nhận, hay xử lý GitHub PAT của chủ dự án. Token chỉ được
đưa vào terminal của họ và cron-job.org, không đi qua phiên làm việc này.

## Bố cục `src/` — gói theo chức năng (23-10-2026)

Gốc `src/` chỉ còn `pipeline.py`; mọi module khác nằm trong một gói. TÊN MODULE GIỮ NGUYÊN
(chỉ thêm tiền tố gói), nên nhãn đã ghi vào sổ như `calendar_alignment.known_non_draw_days`
và mọi chỗ nhắc `module.hàm` trong tệp này vẫn đúng.

    core        miền XSMB, lịch quay, đồng hồ, mã số, I/O nguyên tử, đường dẫn kho (paths), thử lại
    ingest      nguồn, đồng bộ, live (thăm dò tới khi đủ 27 ô), sổ chuẩn Lottery, kiểm dữ liệu
    ensemble    neo mức, trọng số, thành phần, hiệu chỉnh, gộp ý kiến, co ngót, đa dạng đuôi
    stats       thống kê mô tả/kiểm định, ma trận, tín hiệu thống kê, động học số
    soi_cau     cầu vị trí, bảy kiểu cầu, cầu theo đường, tổng – bóng – chạm;
                gói con bridges (quét cầu ghép chéo, cổng kiểm định); module features (đặc trưng cầu)
    ml          ML thành phần và Cầu Kèo: đặc trưng, huấn luyện, dự báo, thách đấu miền
    forecast    xếp chồng, dự báo đầy đủ, học trực tuyến, kho tri thức, Lô VIP (multi_hit_*);
                gói con modeling (dự đoán hằng ngày predictions_today.json), xsmb_agents (hệ ba tác tử)
    evaluation  chất lượng mô hình, sổ dự báo, độ tin cậy, bảng mô phỏng, kiểm toán vận hành
    research    phòng nghiên cứu và phép kiểm tiến cứu đã đăng ký;
                gói con ml_engine (khung học tiếp diễn), vla (phòng thử thách mô hình)
    web         shell, theme, page_output, bằng chứng, thành phần trang dùng chung;
                tài nguyên templates (mẫu HTML/CSS/JS, Jinja) và assets (tệp tĩnh, phông, biểu tượng)
    pages       trình dựng từng trang trong docs/ (build_*), README

Gói cũ đã gom (24-10-2026), không còn gì đứng riêng: `crawler` → `ingest`, `utils` → `core`;
`bridges` → gói con của `soi_cau`, `features` → module `soi_cau/features.py`; `modeling`, `xsmb_agents` → gói con của `forecast`;
`ml_engine`, `vla` → gói con của `research`; `templates`, `assets` → `web/templates`, `web/assets`.
Gói cũ giữ làm GÓI CON vì tên module bên trong chung chung (`engine`, `scanner`, `models`, `backtest`).
Gộp module nhỏ (15-11-2026, 212 → 187 tệp `.py` dưới `src/`): `core.float_noise` và `core.stamp_only_json` vào
`core.atomic_io`; `web.crafto_design` vào `web.page_output`; `soi_cau/features/` (7 tệp) thành một module;
`bridges/{tensor,spec,shadow}` vào `bridges/scanner`; `xsmb_agents/{knowledge,benchmark}` vào `xsmb_agents/engine`;
`modeling/{bundle,explain,risk}` vào `modeling/stacking`; `research/vla/` còn `features`, `models`, `backtest`; Holm
một bản ở `stats.statistical_corrections.holm` (trước có ba bản chép); gỡ `ingest/fetch.py` (việc của `ingest/sync.py`)
và lớp tương thích `pages/build_markdown_dashboard.py`. Module mới chỉ tách khi nó có người dùng riêng.
Lệnh chạy ở cạnh gói chúng điều khiển: `soi_cau/bridges/run_bridge_scan.py`,
`forecast/modeling/run_daily_prediction.py`, `forecast/xsmb_agents/run_xsmb_agents.py`.

- Import: `from ensemble import ensemble_utils` hoặc `from ensemble.ensemble_utils import
  finalize_blend`. KHÔNG import theo tên phẳng cũ — chạy được khi kịch bản đứng cùng thư
  mục, hỏng ở mọi nơi khác.
- Chạy: `PYTHONPATH=src python src/<gói>/<module>.py`. Chạy bằng đường dẫn tệp thì Python
  đặt thư mục của CHÍNH tệp ấy lên `sys.path`, không phải `src`. `pipeline._child_env` tự
  đặt cho mọi bước con; job workflow nào chạy `src/<gói>/…` phải khai `PYTHONPATH` trong
  `env`.
- Đường dẫn tới gốc kho, `src/web/templates`, `src/web/assets` CHỈ qua `core.paths`
  (`REPO_ROOT`, `SRC`, `TEMPLATES`, `ASSETS`). Đừng đếm `Path(__file__).parents[...]`:
  `known_non_draw_days` đọc lịch nghỉ bằng đường dẫn ấy, và sai tầng thì lịch rỗng chứ
  không báo lỗi. Cũng đừng ghép `repo_root / "src" / …` hay `SRC / …` ngoài `core/paths.py`.
- Pack joblib ghi trước đợt gom nhắc lớp bằng tên `ml_models`; `ml/ml_models.py` đăng ký tên
  ấy trong `sys.modules`. Thiếu nó, `MODEL_LOAD_ERRORS` nuốt ImportError và bước dự báo coi
  pack là hỏng mà không báo.
- Module mới vào gói đúng chức năng, không đặt ở gốc `src/`. Gói không được phụ thuộc vòng.
- Chuyển module thì mọi lệnh chạy `src/…py` (workflow, `scripts/`, `pipeline.py`) phải trỏ tệp có
  thật: phép kiểm phụ thuộc của workflow lọc đường dẫn bằng `is_file()`, nên lệnh trỏ chỗ cũ bị bỏ
  qua lặng lẽ và chỉ hỏng khi chạy thật. Tên gói đã gom (`crawler`, `utils`, `bridges`, `features`,
  `modeling`, `ml_engine`, `vla`, `xsmb_agents`, `templates`) không được import lại.
- Bộ lọc `paths:` của workflow phải khớp tệp có thật: GitHub không báo lỗi cho bộ lọc trỏ chỗ trống,
  workflow chỉ lặng lẽ thôi chạy (`vietlott-results.yml` lọc theo ba tệp trong `web/`).
- Phép kiểm "workflow cài đủ thư viện" (`test_workflows._third_party_closure`) truy theo ĐƯỜNG DẪN
  module đầy đủ: theo tên gốc thì `from ingest.sources import …` chỉ đọc `ingest/__init__.py` và bs4
  biến mất — 23 → 24-10-2026 bốn job cần bs4 gián tiếp đã lọt khỏi phép kiểm như thế.
- `tests/repo/test_src_layout.py` canh các điều trên, mỗi luật được ghim trên mẫu dựng sẵn.

`scripts/` chia theo chức năng, bảng nhóm là `tests/test_repo_layout.SCRIPT_GROUPS`: `ops` (vận
hành CI, triển khai), `web` (công cụ dựng và hậu xử lý trang: critical CSS, khung điều hướng, CSP,
DOM; tách khỏi `ops` 24-10-2026), `browser` (kiểm trên Chromium), `reference` (đọc trang tham
chiếu), `release` (bốn kịch bản chốt phát hành), `research` (phép đo tái lập được). Script nằm
đúng hai cấp dưới gốc kho (`parents[2]`), và mọi đường dẫn `scripts/…`
được nhắc ở đâu trong kho phải trỏ tệp có thật. Mọi script trả lời `--help` mà không làm việc thật (17-12-2026): script
Python gọi `argparse.ArgumentParser().parse_args(argv)` ở dòng đầu `main(argv=None)`, trước mọi việc ghi; bốn `.sh` có chốt
tham số trước `cd "$ROOT"`. `tests/repo/test_script_help.py` chạy `--help` của từng script trong bản sao riêng (không
`VN_LOTTERY_ROOT`) và đỏ khi có tệp bị ghi. Trước đó 21/46 script Python không có argparse và `--help` là chạy thật
(`extract_critical_css`, `replicate_top5_special` từng bị chạy nhầm như thế; `documentation/qa/2026-12-17-tham-so-script.md`).

`tests/` chia theo chức năng (24-10-2026), bảng nhóm là `tests/repo/test_repo_layout.TEST_GROUPS`:
mười một nhóm trùng tên gói `src/` mà phép kiểm kiểm (`tests/ensemble/`, `tests/web/`…), cộng
`pipeline` (thứ tự bước của `src/pipeline.py`), `site` (bất biến trên `docs/` đã xuất bản), `worker`
(Worker và phép so Python ↔ JS), `repo` (bố cục kho, workflow, CI, tài liệu). Tên tệp giữ nguyên và
phải DUY NHẤT toàn `tests/`: không có `__init__.py`, pytest nạp phép kiểm theo tên tệp. Gốc kho trong
phép kiểm là `Path(__file__).resolve().parents[2]` (`parents[1]` chỉ để tới `tests/fixtures`):
`parents[1]` cũ trỏ vào `tests/`, `(ROOT / "docs").glob(...)` ra tập rỗng và phép kiểm tham số hoá
không chạy lần nào mà vẫn xanh. Helper dùng chung giữa các nhóm đặt ở gốc `tests/` với tên
`*_helpers.py` (`theme_palette_helpers`, `privacy_helpers`); `conftest.py` đưa `src/` và `tests/` lên
`sys.path`. Quét tệp kiểm thì dùng `rglob`: hai phép kiểm từng `glob("test_*.py")` ở gốc `tests/`.

`documentation/` chia theo chức năng của tài liệu (24-10-2026): `architecture` (thiết kế và hợp đồng,
kể cả hệ thiết kế giao diện và quan hệ số chuẩn), `operations`, `research`, `plans`, `qa` (kể cả
`qa/evaluations/`), `engineering-log`, `history`. Bảng "Bố cục thư mục" trong `documentation/README.md`
là hợp đồng: `tests/repo/test_documentation_index.py` buộc nó khớp thư mục thật và buộc mọi liên kết
tương đối trong MỌI tài liệu trỏ tệp có thật (chuyển tài liệu làm hỏng liên kết của chính nó lẫn của
tệp trỏ tới nó). Đường dẫn `documentation/…` nhắc ở đâu trong kho cũng phải có tệp.

`data/` gom theo gói `src/` sinh ra dữ liệu (24-10-2026), bảng chuyển là `core.paths.DATA_MOVES`:
`stats/` (advanced, conditional, cycle, descriptive_ext, hazard, markov, number_dynamics, pairs,
reference, significance, statistical_signal), `soi_cau/` (path_ui, position_bridges, bridge_pages),
`forecast/` (predict, online, knowledge, multi_hit, agents, feature_attribution), `evaluation/` (history,
model_quality, prob_eval, confidence, fun_draw, prediction_board), `research/` (cũ + hypotheses). Gốc
`data/` chỉ còn sổ chuẩn (`xsmb*`, `regions/`, `excel/`, `non_draw_days.json`…), thứ bên ngoài kho đọc
bằng địa chỉ cố định (Worker đọc `xsmb.json`, trang Live đọc `ai_ml/daily`) và thư mục đã mang tên gói
(`ensemble/`, `ml/`). Đường dẫn cũ hỏng LẶNG LẼ (bước vắng tệp coi là "chưa có dữ liệu"), và trang Live
đọc sổ phỏng đoán bằng đường dẫn MÃ HOÁ base64 trong `live-scorecard.js` mà phép thay chuỗi không thấy;
`tests/repo/test_data_layout.py` giải mã base64, cấm `data/<tên cũ>`, `data_dir / "<tên cũ>"`,
`Path("<tên cũ>")` và hằng số `*_DIR = "<tên cũ>"`. Ai đọc LỊCH SỬ git (`git show <sha>:data/…`, như
hai lệnh `--backfill-from-git`) phải hỏi cả chỗ cũ qua `paths.legacy_data_path` — commit trước ngày gom
giữ tệp ở đó; `fun_draw_ledger.show_data_at` làm việc ấy. Bảng thống kê ghi MỘT bản CSV: bản JSON ghi kèm (52 tệp,
64 MB trong `data/stats/advanced`) không ai đọc và đã bỏ 04-11-2026; JSON chỉ dành cho manifest/chẩn đoán
(`tests/stats/test_no_json_twins.py` quét MỌI thư mục dưới `data/stats`: đến 15-11-2026 sáu bản `number_significance_*.json` còn sót).
Từ 01-12-2026 `data/stats/advanced` chỉ giữ bảng có người đọc: 37 bảng (16 MB) không trang, kịch bản hay workflow nào đọc đã gỡ
cùng mã ghi (cả `stats.advanced_stats`, và bảng theo kỳ, ma trận kỳ, tần suất năm/tháng của `statistical_matrices`); bảng ghi
thêm vào đó phải có trình đọc trong `src/`, `scripts/` hoặc workflow (`tests/stats/test_advanced_tables_are_read.py`). `images/` nằm ngoài `docs/`, chỉ README nhúng nó: ba ảnh `README.j2` dùng là
tất cả; 19 ảnh khác vẽ và commit lại mỗi lượt chốt mà không ai xem đã gỡ (`tests/stats/test_images_are_used.py`).
Dung lượng kho (06-11-2026): `weekly-checks.yml` chạy mỗi thứ Hai, đo gói mỏng 7 ngày bằng `scripts/ops/repo_growth.py`,
đỏ khi quá 40 MB/tuần. Bảng nguồn tăng chia CHÍNH gói ấy, theo chỉ mục của gói, chứ không cộng `objectsize:disk`
của từng blob, và tìm delta LẠI từ đầu (`--no-reuse-delta`): dùng lại cặp delta gói clone kế thừa từ máy chủ
thì trang Miền Trung là delta với trang Miền Nam, và tuần 15-11 báo 24,5 thay vì 18,5 MB. Chỉ đo trên bản clone
ĐẦY ĐỦ; kịch bản từ chối bản nông. Ngày 05-11-2026, số đo trên bản nông của phiên
làm việc báo gói 642 MB (đúng: 608 MB) và tăng 3 MB/ngày (đúng: 4–9 MB/ngày). Số đo và các phương án:
`documentation/plans/2026-11-05-dung-luong-kho.md`. Từ 07-11-2026, hai bảng nghiên cứu ĐẦY ĐỦ không vào git:
`crosslag_rules.csv` và `loto_nextday_given_special_long.csv` (`.gitignore`). Chúng vẫn sinh mỗi lượt và lên
artifact `research-full-tables-*` của `update-data.yml`. Trang Phòng nghiên cứu đọc hai bản cắt mà git theo dõi:
`crosslag_rules_top.csv` (`crosslag_positional_lab.cut_table`) và `current_special_next_loto.csv`
(`conditional_nextday.current_special_rows`). Trang dựng chỉ từ tệp git theo dõi phải trùng trang dựng từ bảng
đầy đủ (`tests/research/test_research_table_cuts.py`). Từ 11-11-2026 thêm năm bảng chẩn đoán không trang nào đọc:
`research_firewall_<mode>.csv`, `path_timelines/path_timeline_<mode>.csv`, `legacy_extensions/pair_recency_loto.csv`; git giữ
`*_top.csv` của chúng. Cặp bảng đầy đủ → bản cắt khai MỘT lần ở `core.table_cuts.FULL_TABLE_CUTS`: `.gitignore`, bước artifact
và từng trình ghi bị buộc khớp với nó. Bảng lớn mới thì thêm vào đó và cắt bằng `core.table_cuts.cut_ranked`. Từ 09-11-2026, `data/excel/*.xlsx` cũng không vào git. Chúng là
bản sao từng ô của `data/xsmb*.csv`. `sync.py` dựng lại chúng mỗi lượt, trước `validate_excel_integrity`, và
`update-data.yml` lưu chúng lên artifact `excel-*` (`tests/repo/test_excel_outputs_out_of_git.py`). Không trang nào
liên kết tới chúng. Nếu cần phục vụ xlsx trên Pages thì phải dựng ở CẢ năm chỗ triển khai, vì mỗi chỗ tải nguyên `docs/`.

## Phiên bản Python và workflow — một nguồn (01-11-2026)

`.python-version` (3.15) là nguồn DUY NHẤT: mọi bước `setup-python` đọc `python-version-file`, ruff `py315`,
Docker engine `python:3.15-slim`; ma trận `vlm-ci.yml` kiểm 3.11 (sàn `requires-python` của engine) và 3.15.
`tests/repo/test_python_version.py` canh. Gói trực tiếp trong `requirements*.txt` ghim ĐÚNG bản (joblib của
mô hình phụ thuộc scikit-learn). Mỗi phiên bản khai MỘT nơi (01-01-2027): lệnh `pip install` của workflow chỉ nêu tên gói đã có trong
`requirements*.txt`, kèm `-c` trỏ tệp khai nó; `-c` chỉ trỏ tệp phẳng (công cụ kiểm thử ở `requirements-tools.txt`), vì tệp lồng thì pip
cài hết. Gói ngoài các tệp ấy (`playwright`, `pymupdf`, `pip-audit`) ghim `==` trong workflow, mọi nơi cùng bản. Engine chỉ khai ở
`vietlott/pyproject.toml`; đừng thêm lại `vietlott/requirements*.txt`: Dependabot đọc cả tệp `.txt` trong thư mục con, chỉ sửa ở đó, nên
11/13 PR của nó đỏ và không PR nào gộp được (`documentation/qa/2027-01-01-mot-noi-khai-phien-ban.md`). Bản nâng nhỏ của một tuần vào
chung một PR; nâng thư viện tính toán vẫn phải so đầu ra pipeline cũ/mới trước khi gộp.
`weekly-checks.yml` chạy `pip-audit` mỗi thứ Hai trên đúng các bản đã ghim của VLA và engine, cộng mọi gói và mọi phần tuỳ
chọn engine mà workflow cài thẳng (`scripts/ops/audit_install_set.py` đọc từ chính các workflow): có lỗ hổng là đỏ, trừ lỗ hổng CHƯA có bản vá đã khai trong
`.github/accepted-vulnerabilities.json` (lý do mã không đi qua chỗ hỏng, hạn xem lại ≤ 100 ngày); có bản vá, đổi bản hay quá hạn là đỏ lại
(`scripts/ops/audit_report.py`, `documentation/qa/2026-12-24-lo-hong-chua-co-ban-va.md`). Đổi phiên bản thì chạy lại phép so đầu ra pipeline cũ/mới
(`documentation/qa/2026-11-01-python-3-15-va-dong-bo-keno.md`): đợt này xác suất công bố trùng từng bit.
Bộ đọc CSV mặc định của pandas ≥ 3.1 đúng từng bit nên không còn `float_precision`
(`tests/core/test_csv_float_round_trip.py`).
Mười ba workflow (31-12-2026, trước đó 28; `documentation/qa/2026-12-31-tinh-gon-workflow.md` ghi việc của từng tệp đã gỡ nay ở
đâu). Trước khi thêm tệp mới, xem việc ấy có là một job hay một bước của workflow đang có không. Workflow theo giờ phải tự hỏi
«có việc không» bằng thư viện chuẩn, TRƯỚC bước cài (`scripts/ops/finalization_due.py`, `vietlott/scripts/updates_due.py`, job
`due` của miền). Nối hai workflow bằng lời gọi API theo tên tệp, đừng dùng `workflow_run`: nó không nổ sau một lượt do
`GITHUB_TOKEN` gọi (0/28 lượt chốt kỳ, so với 81/81 lượt đẩy mã và hẹn giờ). Mắt xích và bản đồ
`documentation/operations/workflow-map.md` dựng bằng `scripts/ops/workflow_map.py --write`;
`tests/repo/test_workflow_map.py` canh. `overdue-alarm.yml` (24-12-2026) chạy hai lượt mỗi ngày và đỏ khi một trong mười sổ
kết quả thiếu kỳ đã quay quá 12 giờ, hoặc khi một workflow có `cron` đỏ từ ba lượt liền và 12 giờ chưa có lượt xanh
(`scripts/ops/check_overdue.py`). Sổ kết quả mới thì thêm vào `ledger_findings`; workflow mới có `cron` được canh sẵn. Đừng nới
ngưỡng cho hết đỏ: phát lại sáu tuần lịch sử thật không có lần báo nhầm nào
(`documentation/qa/2026-12-24-bao-dong-qua-han.md`). Dựng lại trang Vietlott mà chỉ đổi giờ dựng thì KHÔNG commit
(`scripts/web/stamp_only_change.py`).

## Khung ứng dụng

Mọi trang đi qua `page_output.write_page`, và **chỉ ở đó** khung dùng chung
được bọc vào (`_attach_shell` -> `app_shell.wrap_page`). Đừng chép khung vào
từng trình dựng: chép là để chúng trôi khỏi nhau.

    src/web/app_shell.py              dựng HTML: dải biểu tượng, dải chi tiết, thanh trên
    src/web/templates/app_shell.css   hình học và màu, theo số đo trang tham chiếu
    src/web/assets/app-shell.js       thu/mở, đổi nhóm, hai tìm kiếm độc lập
    src/web/assets/app-theme.js       khôi phục/đổi màu, OS và storage sync
    src/web/app_icons.py              SVG Lucide cho nội dung / global search
    src/web/nexlink_icons.py          SVG Nexlink gốc cho rail / sidebar / header

Điều hướng khai một lần ở `ui_theme.SITE_NAV_SECTIONS` — 8 nhóm chức năng,
chia cụm có tiêu đề. `SITE_NAV` là bản phẳng được suy ra cho các trình dựng
và tìm kiếm. Thêm mục ở `SITE_NAV_SECTIONS`, không thêm ở `app_shell.py`.
Menu ứng dụng (nút ảnh đại diện, lối dễ bấm nhất trên điện thoại) suy ra từ trang ĐẦU của mỗi nhóm
(`app_shell.trang_chinh`) và có nút «Tất cả chức năng» mở menu đầy đủ; đến 14-12-2026 nó là năm mục viết cứng nên thiếu
`thong-ke.html`, `du-doan-ky-toi.html` và mọi nhóm thêm sau. Đổi khung thì chạy `scripts/web/refresh_navigation.py`:
`test_every_published_page_offers_the_current_app_menu` đỏ khi trang xuất bản còn menu cũ
(`documentation/qa/2026-12-14-menu-ung-dung-mobile.md`).

**Tiền tố lớp phải là `app-`, không phải `vla-`.** Phép kiểm riêng tư
`test_no_page_spells_out_where_the_data_lives` cấm chuỗi `vla` trong mọi tệp
xuất bản, vì nó xuất hiện trong đường dẫn GitHub Pages của kho.

Số đo phải giữ (`test_every_page_pins_the_measured_shell_geometry` canh):
dải biểu tượng 80px, dải chi tiết 240px, thanh trên 80px, bo 8px. Và dải chi
tiết **phủ lên** nội dung — `margin-left` của `.app-main` không đổi khi mở.

**Bọc khung phải LUỸ ĐẲNG và phải SỬA được trang đã bọc chồng.**
`docs/live.html` là trang duy nhất viết tay, nên mỗi lượt pipeline đọc lại
chính bản đã có khung. Ngày 24-09 nó dày lên 11 lớp vì `ui_theme.dock()` trả
`<nav>` KÈM một `<script>`: gỡ nav mà sót script thì đuôi khung không còn ở
cuối thân trang và bước bóc bỏ cuộc. Dock đã nghỉ; mẫu lịch sử được lưu trong
`tests/fixtures/legacy_ui_dock_script.html`. `wrap_page` gỡ cả nav lẫn script,
kể cả khung có thứ tự thuộc tính đã chuẩn hóa, và
`test_a_page_nested_the_way_the_pipeline_nested_live_is_repaired` dựng lại
đúng hình dạng ấy. Job `verify-published-pages` trong `update-data.yml` chạy
các phép kiểm bất biến trang trên mỗi commit của pipeline.

## Giao diện — trạng thái hiện tại

Giao diện đang phát triển theo yêu cầu ngày 26-09-2026 kết hợp Crafto Application
với khung Nexlink. Dark/Light phải đồng bộ trên mọi trang; KHÔNG khôi phục
khối pinlight cũ. Dock chân trang đã nghỉ, không sinh lại. Bộ "Master Design System" trong lịch sử không phải nguồn chuẩn. Mười chín
trình dựng rời (`build_docs`, `build_dashboard`,
`build_model_quality`, `build_confidence_page`, `build_position_bridges`,
`build_bridge_pages`,
`build_markdown_dashboard_v3`,
`build_landing_page`, `build_fun_prediction`,
`build_research_lab`, `build_stat_pages`, `build_traditional_results`,
`build_multi_hit_page`, `build_next_draw_page`, `build_stats_overview`, `build_special_trend`, `build_special_methods`,
`build_number_tools`, `build_self_study`) sinh ra 36 trang trong `docs/`, gọi từ khối
`if not args.skip_docs` của `src/pipeline.py`; `build_not_found_page` dựng `docs/404.html`.

Hai trang tổng hợp (13-12-2026, `documentation/qa/2026-12-13-trang-thong-ke-va-du-doan.md`): `thong-ke.html` «Tổng quan
thống kê» (Đặc Biệt → LOTO → quan hệ giữa các kỳ → kiểm định, dẫn tới đủ mười trang của nhóm «Thống kê») và
`du-doan-ky-toi.html` «Dự đoán kỳ tới» (mọi danh sách của sổ phỏng đoán kỳ tới, Đặc Biệt trước LOTO sau, mỗi danh sách kèm
luật trúng, xác suất chọn bừa và thành tích từ `board_record`). Khung dùng chung `web.hub_ui` + `templates/hub_pages.css`
(lớp `app-hub-*`). Danh sách mới thêm vào `prediction_board.SOURCES` thì xếp chỗ trong `build_next_draw_page.SECTIONS`
(phép kiểm buộc mỗi danh sách đúng một chỗ, đúng phần theo `kind`). Sổ kỳ đích không sau kỳ đã lưu thì trang ở trạng thái
chờ, không mượn số của kỳ đã quay. Gan trên trang tổng quan theo đúng định nghĩa của `stat_pages.js`.

Trang thống kê trùng đã gộp (10-12-2026, `documentation/qa/2026-12-10-gop-trang-thong-ke-trung.md`): Bảng Đặc Biệt
tuần/tháng/năm là MỘT trang `bang-dac-biet.html` có ba nút cách xem (`?xem=tuan|thang|nam`); bảng gan Đặc Biệt theo bộ số
vào `chu-ky-dac-biet.html` (thêm cột «Về gần nhất»); trang Tổng hợp bỏ vì chỉ chép bảng của Tần suất LOTO, Đầu đuôi và Chu
kỳ (phân bố «Theo Tổng» chuyển sang Đầu đuôi); `landing.html` (bản sao từng byte của `index.html`) bỏ. Đợt 2 (11-12-2026,
theo quyết định của chủ dự án): `statistics.html` bỏ hẳn (đọc lại đúng các CSV của khối thống kê trang chủ; nhóm rail «Thống kê»
chỉ chứa nó nên rail còn bảy nhóm; 13-12-2026 nhóm «Thống kê» trở lại, gộp hai nhóm thống kê LOTO/Đặc Biệt, rail còn sáu); hai trang `ml_top10_*` thành nhóm «Thành phần học máy» cuối `dashboard.html`
(`#app-dash-ml-loto`, `#app-dash-ml-de`, `web.dashboard_tables.ml_card`); `landing_desktop.html` (trang chủ với một lớp `body`) bỏ,
trang chủ chỉ có một bố cục. Địa chỉ cũ còn dùng
được: Pages trả `docs/404.html` cho đường dẫn vắng, và trang ấy chuyển sang trang mới theo `RETIRED_PAGES` của
`build_not_found_page`. Gỡ hay gộp trang nữa thì thêm dòng vào `RETIRED_PAGES`, đừng tạo trang mới trỏ về cũ.

Đọc trước khi sửa frontend:

    documentation/architecture/ui-design-system.md

Stylesheet chuẩn là **`assets/ui.css`**. `assets/vla.css` là tên đã nghỉ;
`tests/site/test_published_ui_contract.py` làm đỏ trang nào còn trỏ vào nó.

### Ngôn ngữ thị giác — lấy từ trang tham chiếu, ĐÃ ĐO

Bảng màu và hiệu ứng lấy theo trang mẫu chủ dự án chọn (một chủ đề thương mại
dựng trên Bootstrap 5). Ta KHÔNG bê tệp của họ về — kho này viết CSS tay,
không framework — mà đọc ngôn ngữ thị giác rồi tự viết. Proxy môi trường phát
triển chặn trang đó, nên đọc qua runner Actions:
`.github/workflows/inspect-reference.yml`, `tool=design`.

    nền           --solitude-blue #f0f4fd -> --selago #eaedff
    nhấn          --base-color #2946f3, --majorelle-blue #724ade
    bóng          luôn đen 8%: 0 0 10px / 0 0 25px / 0 20px 60px
    bo góc        16px cho thẻ, 24px cho dải tiêu đề, 50px cho viên thuốc
    nhịp          .3s; đường cong cubic-bezier(.12,0,.39,0) và (.37,0,.63,1)
    quầng sáng    radial-gradient thay cho phần tử có filter:blur(20-30px)

**KHÔNG lấy nguyên mọi mã màu của họ.** Màu chữ mờ `--medium-gray #717580` của
trang mẫu chỉ đạt **3,96:1** trên nền `#eaedff` — trượt AA. Lấy sắc độ của họ,
còn độ đậm thì phải đo lại. Cùng lý do với `--green #2ebb79` (2,24:1),
`--golden-yellow #fd961e` (1,99:1) và `--red #dc3131` (4,21:1): chúng là màu
TÔ, không phải màu CHỮ.

Đổi bảng màu thì đổi ở **`src/web/ui_theme.py`** (token dùng chung) và
**`src/web/templates/ui_visual_system.css`** (lớp skin). Bốn phép kiểm canh:

- `test_every_text_token_reaches_aa_on_every_surface_it_sits_on` — mọi token
  chữ trên mọi bề mặt, cả ba khối màu.
- `test_both_dark_blocks_declare_the_same_tokens` — `@media
  prefers-color-scheme`, `.dark` và `[data-ui-theme="dark"]` phải trùng nhau.
- `test_the_three_copies_of_the_page_background_agree` và
  `test_the_first_frame_paints_the_background_from_tokens_not_a_copy` — màu nền
  từng có BỐN bản sao (`ui_theme`, module sinh ra, bản dự phòng trong
  `css_links`, và một chuỗi ghim trong `scripts/web/extract_critical_css.py`).
- `PAGE_GROUND` / `BRAND_RAMP` trong `tests/web/test_ui_design_system.py` là HỢP
  ĐỒNG: mọi chủ sở hữu style phải khai cùng một nền và cùng một dốc nhấn.

`documentation/architecture/VLA_MASTER_UIUX_SPEC.md` là bản prompt thiết kế của chủ dự án,
giữ lại để tham chiếu. Nó **chưa có hiệu lực** — tầng trình bày nó mô tả đã
bị gỡ. Đừng coi nó là luật của kho cho tới khi chủ dự án nói bắt đầu lại.

Thứ tự dựng có ràng buộc thật, không phải quy ước: `build_docs.py` và
`build_landing_page.py` cùng ghi `docs/index.html`, và bản của landing là bản
đúng; `build_fun_prediction.py` chèn bảng vào `docs/index.html` nên phải chạy
SAU landing; `build_stat_pages.py` nhúng lịch sử nên phải chạy sau khi dữ
liệu đã chốt.

Giữ nguyên các phép tính thống kê, dữ liệu lịch sử, mô hình học máy và hợp
đồng dữ liệu đang có.

Luôn soi trang đã render thật và chạy các phép kiểm liên quan TRƯỚC khi nói
là xong.

## Ràng buộc kỹ thuật đã đo, không phải gợi ý

- **CSS viết tay**, không Tailwind, không framework JS. Kho không có
  `package.json` và GitHub Pages phục vụ tệp tĩnh từ `docs/`.
- **Không cống HTML, trên TOÀN kho.** Mọi mã dựng DOM đi bằng `createElement`
  + `textContent`. Ba hàm dùng chung ở đầu `src/web/templates/stat_pages.js` —
  `mk`, `put`, `fill` — là lối duy nhất; `frequency_bento.js` dùng lại chúng
  vì cả hai tệp nằm trong CÙNG một thẻ `<script>`.

  Trong `mk(tag, attrs, kids)`, thứ tự khoá của `attrs` LÀ thứ tự thuộc tính
  in ra, và giá trị rỗng thì bỏ hẳn thuộc tính. Hai quy ước ấy không phải
  thẩm mỹ: chúng giữ cho `outerHTML` sau khi dựng trùng từng byte với bản
  chuỗi cũ, tức phép so DOM trước/sau là phép so thật.

  Nợ này TỪNG có: 15 chỗ trong `stat_pages.js` và `frequency_bento.js`, và
  phép kiểm khi ấy chỉ soi ba đường dẫn nên không thi hành được luật. Nay
  `test_nothing_published_to_the_browser_uses_an_untrusted_html_dom_sink` quét
  mọi `src/**/*.js`, `src/**/*.py`, `docs/**/*.html` VÀ `docs/**/*.js`, còn
  `test_the_dom_sink_rule_itself_catches_a_sink` ghim chính luật trên mẫu dựng
  sẵn để một lần `rglob` hỏng không thu tập quét về rỗng. Luật cấm cả việc
  NHẮC TÊN cống trong chú thích — viết "gán chuỗi HTML" thay vì gọi tên.

  `docs/**/*.js` phải khai riêng, không suy ra được từ `src`: các tệp trong
  `docs/assets/` (`matrix-virt.js`,
  `apply-data-styles.js`, `css-async.js`) KHÔNG có bản nguồn nào dưới `src`
  mà trang sinh ra vẫn nạp chúng.
- **Không vẽ danh tính nguồn dữ liệu ra trình duyệt.** Hai phép kiểm canh:
  `test_no_page_spells_out_where_the_data_lives` (mọi trang) và
  `test_the_live_page_never_renders_a_source_field` (trang live).
- **Chỉ `Content-Security-Policy` được phép chứa tên host thật.** Phép kiểm
  `test_the_only_place_a_real_host_may_appear_is_the_policy_header`. Từ 01-11-2026
  `tests/site/test_published_page_policy.py` buộc MỌI trang khai đúng MỘT thẻ CSP trong `<head>`,
  trước mọi `<script>`/`<link>`/`<style>`, trùng từng chữ `web_security.CONTENT_SECURITY_POLICY`
  (chỉ `connect-src` được nới cho host Worker). Đọc bằng bộ phân tích HTML: ba trang landing có
  thuộc tính đã chuẩn hoá thứ tự (`content` trước `http-equiv`), phép dò chuỗi trượt chúng.
- **`frame-ancestors` bị bỏ qua trong `<meta>`.** Nó chỉ có hiệu lực ở HTTP
  header, và GitHub Pages không đặt được header.
- **Giữ `docs/.nojekyll`.** Thiếu nó, Jekyll ăn mất mọi tệp bắt đầu bằng `_`.
  `test_github_pages_keeps_files_that_start_with_an_underscore` buộc tệp có và được git theo dõi.
- **Không thêm workflow nào xuất bản Pages từ GỐC KHO.** `static.yml` từng
  làm thế và thắng cuộc đua deploy với `pages.yml`, khiến site 404.
  `pages.yml` là workflow deploy duy nhất.

## Thuật ngữ hiển thị

Chữ **"Đề"** hiển thị cho người đọc phải viết là **"Đặc Biệt"**. KHÔNG đổi
định danh kỹ thuật: `mode="de"`, `p_de`, `weights_de.json`, `picks_de.json`,
tên cột, tên biến — giữ nguyên hết.

## Trọng số tổ hợp

Đọc trọng số CHỈ qua `ensemble_utils.load_ensemble_weights(data_dir, mode)`.
Hiện xuất xứ CHỈ qua `ensemble_utils.weights_provenance(data_dir, mode)`.
Không tự đọc `weights_<mode>.json` rồi suy ra, và không suy xuất xứ bằng cách
so trọng số với mặc định — phép suy ấy nói sai với một tệp hoàn toàn lành.

Cổng thẩm định ngoài mẫu trong `src/ensemble/learn_ensemble_weights.py` chỉ đề bạt
vector đã học khi nó thắng **mặc định** trên lát kiểm ngoài mẫu. Mốc so sánh
KHÔNG được là vector đương nhiệm: lần chạy trước đã khớp trên chính những
ngày đó, nên phép so ấy rò rỉ và luôn báo thắng.

Cổng của mô hình xếp chồng (`meta_predictor.quality_gate`) cùng tinh thần:
phải thắng CẢ tổ hợp tuyến tính hiệu chỉnh LẪN dự báo hằng số (Đặc Biệt 1/100,
LOTO tần suất của các ngày trước lát thẩm định). Ngày 25-09-2026 tổ hợp tuyến
tính làm nhọn xác suất (a=4,89) và thua cả hằng số, nên một mô hình không hơn
hằng số (+0,0086%) vẫn "thắng 46%" và được trộn vào production. Thắng một đối
thủ hỏng không chứng minh được gì.

## Độ tin thành phần ML — không có kỹ năng thì không tin

Một luật cho mọi thành phần học: `trust = ml_train.model_trust(s) = clip(20·s, 0, 1)`, s là kỹ năng thẩm định so với nền;
xác suất công bố = `trust·thô + (1 − trust)·nền`. Đừng khôi phục sàn 0,35 (nó làm LOTO kém hằng số).
- ML thành phần: trust = 0 thì mọi xác suất bằng nền; `ml_predict.rank_predictions` xếp hoà theo xác suất thô.
- Cầu-kèo (`cau_keo_ml`, trọng số tổ hợp 0,30): trust và nền học trên khối thẩm định, lưu trong gói, đọc CHỈ qua
  `cau_keo_ml.trust_from_pack` (không có mặc định; gói thiếu luật tin thì học lại); `ml_prob_raw` giữ xác suất thô;
  `validate_cau_keo_domain` canh `prob` đúng bằng bản đã co. Dòng `p_cau` cũ trong sổ `data/evaluation/history/pred_<mode>.csv`
  là xác suất THÔ: nơi HỌC từ sổ (trọng số, hiệu chỉnh, xếp chồng) và bảng đóng góp gọi
  `availability_from_history_day(..., current_policy=True)`. Đổi định nghĩa một thành phần thì tăng
  `ensemble_components.COMPONENT_POLICY`, đừng viết lại sổ.
- Ba tác tử (`forecast.xsmb_agents.algorithms`): cùng luật cho CẢ BA. Đến 25-12-2026 tần suất và Markov phát thẳng số thô nên
  số Đặc Biệt đứng đầu in trung bình 1,3% và 1,8%. Hai tác tử ấy thẩm định trên 365 kỳ bằng `walk`, bản DUY NHẤT của cách tính
  thô; mạng trên 30 kỳ. Mỗi định nghĩa một SỔ (họ `online.AGENT_RECIPE` = `xsmb_three_agents_v<AGENT_POLICY>`); đổi định nghĩa
  thì tăng `AGENT_POLICY`, đổi họ và thêm họ cũ vào `RETIRED_AGENT_FAMILIES` — `retire_superseded_ledgers` cất nguyên sổ cũ,
  không chấm lại. Năm số của hệ (`EnsembleResult.picks`) xếp theo phần của ba tác tử, hoà thì theo điểm thô; đừng xếp theo hỗn
  hợp ứng viên: mọi độ tin bằng 0 thì đó là bản sao của tổ hợp đang công bố.
- Lô VIP (`multi_hit_forecast.measure_trust`, 25-12-2026): cùng luật trên 365 kỳ đã chấm, dưới 60 kỳ thì 0. Trước đó trang in
  thẳng số thô, cao tới 1,24 lần nền trong khi kém nền (z = −2,05). `raw` là số thô, `printed` là số in; năm con xếp theo điểm
  của mô hình nên độ tin không đổi chúng.
- Con số in ra là số ĐẾM ĐƯỢC hoặc số đã qua luật tin. Xác suất lưu và nhúng chỉ theo đơn vị 0–1, hàm in luôn nhân 100; đừng đoán
  đơn vị theo độ lớn (đến 25-12-2026 khung căn cứ của trang chủ in 100,0% cho 98/100 số Đặc Biệt vì thế). Đặc trưng làm trơn như
  `cond_de_rate` = (c + 1)/(n + 10) là đầu vào của mô hình, không in như tỉ lệ: trích số đếm (`cau_keo_ml._evidence_line`,
  `multi_hit_forecast.follow_reasons`). Tỉ lệ trúng của mô hình luôn in cạnh mức chọn bừa và p (`build_landing_page._beside_chance`).
- Phòng chiến lược (`research.strategy_lab`, 25-12-2026): 20 luật chọn số cố định không học gì từ sổ, nên cổng xét CẢ SỔ bằng p chính
  xác (`fair_tail`), BH ≤ 1%. Đừng quay lại cổng trên 25% kỳ cuối: khoảng ấy trượt và được xét lại mỗi tối, nên 536/2 806 ngày của sổ
  thật có luật «ĐẠT» mà sau đó không luật nào hơn chọn bừa (`documentation/qa/2026-12-25-cong-phong-chien-luoc.md`).
- Bảng dò nhiều quy tắc xếp theo tiêu chí ĐÃ CHỌN chúng (p huấn luyện) và in cả huấn luyện, kiểm định, giữ lại. Đừng xếp theo số đo của
  tập giữ lại (25-12-2026: bảng vị trí chéo in 1,43 cho quy tắc may nhất trong 5 832), đừng in cặp hay số mạnh nhất mà không kèm cặp may
  nhất của kỳ quay công bằng (`core.xsmb_domain.pair_chance_maximum`; `documentation/qa/2026-12-25-bang-xep-theo-tap-giu-lai.md`).
- `ml_engine`: trọng số mũ trên log-loss (`aggregation.ExponentialWeights`) rồi cổng `fallback.SafeModeController`; đo
  kỹ năng trên phép trộn TRƯỚC cổng (đo trên dự báo đã qua cổng thì trust = 0 và cổng không bao giờ mở lại).

Số đo (z của từng thay đổi) và lịch sử: `documentation/architecture/claude-md-chi-tiet.md`, mục «Độ tin thành phần ML».

## Neo mức LOTO của tổ hợp — một phép chốt cho mọi nơi

`ensemble_utils.finalize_blend(p, mode)` là phép chốt của tổ hợp tuyến tính TRƯỚC hiệu chỉnh:
Đặc Biệt = `floor_distribution`; LOTO = `anchor_loto_level`, tức `Σp = 100·LOTO_BASELINE_RATE ≈ 23,82`
(số con khác nhau kỳ vọng mỗi kỳ), nhân cùng một hệ số nên giữ thứ hạng. Hai nhánh cầu vị trí
thổi tổng lên 24,5 và 26,5 (lời nguyền người thắng khi chọn top quy tắc), nên trước đó tổ hợp LOTO
kém hằng số chỉ vì SAI MỨC. Mọi nơi chấm vector tổ hợp — `predict_nextday_2d`,
`learn_ensemble_weights`, `meta_predictor._baseline_validation`, `model_quality`,
`feature_attribution` — phải gọi hàm ấy; đừng chép lại `clip01`
(`tests/ensemble/test_loto_level_anchor.py`). Ngoại lệ duy nhất là dựng lại ngày ĐÃ công bố: sổ ghi
`policy_blend`, và trang Chất lượng chốt dòng cũ (không có cột) bằng `anchor_loto=False`.
Số đo: `scripts/research/benchmark_component_trust.py`,
`documentation/research/2026-10-04-ra-soat-thanh-phan-to-hop.md`.

Mức nền LOTO lấy CHỈ từ `core.xsmb_domain` (25-12-2026). Trong MỘT giải không có hai số trùng nhau: 0 lần trong 4 306 kỳ, còn
27 lần rút độc lập thì phải có 281. Vì thế một số có về ở 23,817% số kỳ (không phải 23,766%), hai số cùng về 5,512%, một số về
≥ 2 nháy 2,936%. Số nháy kỳ vọng vẫn 0,27 và Đặc Biệt vẫn 1%. Đừng viết `1 − 0,99²⁷` hay `Nhị thức(27; 1/100)`, đừng dựng kỳ quay
công bằng bằng `integers(0, 100, size=27)`: dùng `absent_rate`, `present_law`, `nhay_law`, `repeat_rate`, `appear_rate`,
`fair_endings`. `tests/repo/test_loto_rate_has_one_source.py` canh; số đo ở
`documentation/qa/2026-12-25-muc-nen-khong-trung-trong-giai.md`.

## Chất lượng mô hình — chấm thứ đã CÔNG BỐ

Trang Chất lượng mô hình và bộ theo dõi `src/evaluation/skill_monitor.py` chấm chính
vector xác suất đã công bố trước kỳ quay
(`data/forecast/predict/predict_next_<mode>_all_<ngày>.csv`) với kết quả quay thật.
Bản dựng lại từ `data/evaluation/history/pred_<mode>.csv` bỏ qua hiệu chỉnh và tầng xếp
chồng — tức chấm một mô hình KHÁC — nên chỉ dùng khi chưa đủ `MIN_DAYS` kỳ.

`skill_monitor` chạy trong job `verify-published-pages` trên mỗi commit của
pipeline và làm lượt đỏ khi kỹ năng ngoài mẫu rời vùng 0 theo HƯỚNG NÀO CŨNG
VẬY (z=3, cửa sổ 60 kỳ). Kỳ quay đã kiểm là ngẫu nhiên: tệ hơn là hồi quy,
tốt hơn thì phải kiểm lại trước khi tin. Đừng "sửa" báo động ấy bằng cách nới
ngưỡng.

Bộ tự học (Hedge hai chế độ, sổ ba tác tử, kho tri thức, xếp chồng đã học) phải học tới kỳ mới nhất:
`production_audit.stale_learners` làm đỏ kiểm toán ĐẦY ĐỦ (job `reconcile` của `update-data.yml`; không phải `--consistency-only`
của release_check, chạy cả lúc kết quả chuẩn đã commit mà phân tích chưa) khi một bộ thoát mã 0 mà bỏ qua kỳ mới. Trọng số tổ hợp không bị
đòi vì nó cố ý đứng yên khi sổ đủ năm thành phần chưa đủ ngày. Trạng thái và ngày tự bật của từng bước:
`documentation/qa/2026-11-15-tu-hieu-chinh.md`.

Mọi sổ cái "đọc lại rồi ghi lại toàn bộ" ghi qua `src/core/atomic_io.py` (tệp tạm + `os.replace`).
Đừng quay lại `open("w")`/`to_csv(path)`: chết giữa chừng để lại sổ cụt và lần sau mất dòng cũ
(`tests/core/test_atomic_ledgers.py`). Sổ `data/evaluation/history/pred_<mode>.csv` ghi CHỈ qua
`record_pred_history.write_history` (nhãn `y` kiểu `Int64`): trước 04-11-2026 hai bước của mỗi lượt ghi `0.0` rồi `0`, viết
lại cả 27 800 dòng mà không giá trị nào đổi (`tests/evaluation/test_pred_history_ledger.py` đòi dòng cũ giữ từng byte).

Chạy lại trên CÙNG dữ liệu phải ra CÙNG tệp (05-11-2026: lượt chạy lại sau khi gộp PR ghi lại 125 tệp). `sort_values` một
khoá và `argsort` khai `kind="stable"`, `argpartition` bị cấm (`tests/repo/test_stable_sorting.py`): sắp xếp mặc định xếp phần
tử hoà theo lệnh vector của CPU runner. Trang chỉ khác dấu giờ dựng (`page_output.PAGE_BUILD_STAMPS`) và xlsx chỉ khác giờ lưu
thì giữ tệp cũ (`atomic_io.write_text_unless_only_stamps`, `atomic_io.save_xlsx`); dấu giờ dựng kiểu mới phải vào
`PAGE_BUILD_STAMPS` — mỗi mẫu được ghim vào một trang thật. Dòng `ensemble_history.csv` có số đo trùng giữ giờ ghi đầu.
Lượt chạy lại 11-11-2026 (không có kỳ mới) vẫn commit 57 tệp; đo lại 14-11 trên máy phiên làm việc, lượt chạy lại thứ hai
ghi lại 42 tệp, sau bản sửa 0. Năm nhóm: (1) Sau mỗi bước, `pipeline._run` trả mọi JSON trong `data/` chỉ khác bản HEAD ở khoá
dấu giờ ghi (`core.atomic_io.WRITE_STAMP_KEYS`) và mọi trang `docs/*.html` chỉ khác ở `PAGE_BUILD_STAMPS` về đúng bản
HEAD, NGAY sau bước ấy vì bước sau đọc dấu giờ (mã thí nghiệm `EXP-…-<ngày>` lấy ngày từ cổng Cầu Kèo). So với HEAD chứ không
với tệp trên đĩa: trang chủ ghi hai bước (khung rồi bảng mô phỏng) nên `write_page` một mình không giữ được. Từ 14-11-2026 phép so
JSON và mọi bảng CSV trong `data/` còn bỏ qua NHIỄU SỐ THỰC giữa các CPU runner (`core.atomic_io.same_tree_up_to_float_noise`, ≤ 10⁻⁹ tương đối, cùng ngưỡng
Vietlott; bảng không tính thứ tự dòng vì nhiễu đổi chỗ được hai dòng gần hoà): `np.corrcoef`, `np.dot`, hàm đặc biệt scipy lệch bit
cuối theo lệnh SIMD. Đo trên lịch sử: bắt 3/3 tệp nhiễu của lượt chạy lại sau PR #223 và 21 bảng + 10 JSON của lượt 09-11, không
bắt nhầm tệp nào của hai lượt hằng ngày 10-11 và 14-11. Số nguyên, chuỗi, mã có số 0 đầu, cờ đúng/sai vẫn so tuyệt đối.
Hai chỗ vượt mức ấy tự lo (31-12-2026): `predictions_today.json` chỉ ghi lại khi kỳ đích hay một số đổi quá 10⁻⁸, và
`board_record.chance_band` so đường mô phỏng bằng số NGUYÊN mục trúng (trừ kỳ vọng rồi mới so thì bit cuối dời dải tới 3 mục).
(2) Pack xếp chồng ghi qua `model_io.dump_pack_unless_equivalent` (so `joblib.hash` sau khi tuần tự hoá lại, vì numpy đặt bước
nhảy tuỳ ý cho chiều dài 1). (3) Báo cáo ba tác tử ghi `sort_keys`; sổ bảng mô phỏng giữ dòng cũ khi bảng trùng. (4) `write_page`
là điểm bất động: khối `ui-source-detail-layout` bóc rồi chèn lại; trước đó `regional-results.yml` và pipeline đổi chỗ nó qua lại
trên sáu trang chi tiết mỗi ngày (`tests/web/test_write_page_fixed_point.py`). (5) Thứ tự bước: `DASHBOARD.md` sau bảng mô phỏng,
bảng 50 cặp dựng lại sau Cầu Kèo, dọn artifact TRƯỚC khi chấm (`tests/pipeline/test_rerun_stable_order.py`): ba chỗ này làm bản
HẰNG NGÀY sai, chỉ lượt chạy lại mới đúng.

`cleanup_artifacts` xoá artifact quá 45 ngày, nên kỹ năng từng kỳ được ghi
vào sổ cái `data/evaluation/model_quality/published_skill.csv` TRƯỚC khi dọn (lần ghi đầu
giữ nguyên, không bị đè). Đừng xoá sổ ấy: nó là chuỗi đánh giá duy nhất dài
hơn hạn giữ artifact.

Sổ `data/evaluation/prob_eval/ensemble_history.csv` ghi đơn vị Brier trên từng dòng (`brier_unit`): Đặc Biệt
trước 04-09-2026 là TRUNG BÌNH 100 lớp, sau đó là TỔNG — nhảy 100 lần là đổi đơn vị. Đừng sửa giá
trị cũ; nhãn được gắn bằng bất biến trong `prob_eval_history.label_brier_units`.

## Bảng mô phỏng và sổ nhật ký của nó

Bảng mô phỏng trang chủ (`build_fun_prediction.py`) rút 2 số cuối theo xác suất mô
hình; tiền tố là số ngẫu nhiên. `src/evaluation/fun_draw_ledger.py` ghi mỗi kỳ bảng đang hiện
vào `data/evaluation/fun_draw/ledger.csv` và chấm với kết quả thật (Đặc Biệt trúng đúng / trúng
lộn, số vị trí LOTO có về). Bảng chỉ được ghi TRƯỚC 18:10 giờ Việt Nam của kỳ đích;
sau đó dòng ấy đóng băng. Lịch sử trước khi có sổ nạp từ git bằng đúng luật đó
(`--backfill-from-git`). Đừng xoá sổ, đừng nới giờ khoá.

## Sổ phỏng đoán trong ngày và bảng đối chiếu trang Live — 21-10-2026

`src/evaluation/prediction_board.py` (bước pipeline sau `build_fun_prediction`) chụp MỌI danh sách số các trang
công bố cho kỳ tới — tổ hợp Top 10, Cầu Kèo, ML, hệ ba tác tử, Lô VIP, xiên 2, cầu đẹp nhất, bảy trang
soi cầu, soi đường, bảng mô phỏng — vào `data/evaluation/prediction_board/<kỳ>.json`; trang Live
(`src/web/assets/live-scorecard.js`) đặt từng danh sách thành hai hàng "Trước giờ quay" / "Sau giờ quay"
cạnh kết quả đang về. Sổ chỉ được ghi TRƯỚC 18:10 giờ VN của kỳ đích (`fun_draw_ledger.cutoff_utc`),
sau đó đóng băng và không tạo mới: nhiều tệp nguồn không mang ngày và bị ghi đè cho kỳ sau lúc ~19 giờ.
Nguồn nào không tự khai đúng kỳ đích thì BỎ, ghi vào `missing`. Tệp soi đường
`path_ui/predict_next_*_<ngày>.csv` mang NGÀY DỮ LIỆU (manifest `anchor_date`) và dự báo kỳ kế tiếp —
khác mọi `predict_next_*` khác (mang ngày quay); đọc theo ngày quay là chấm danh sách của kỳ trước.
Mỗi mục mang luật trúng của chính trang liệt kê nó (`rule`: LOTO tổng nháy ≥ t, xiên cần đủ số, Đặc
Biệt thuộc tập, cầu Đặc Biệt "chạm" theo chữ số) và `base` = xác suất CHÍNH XÁC của đúng sự kiện ấy khi
kỳ quay công bằng; hàng sau giờ quay chỉ "trượt" khi phần kết quả liên quan đã đủ. Kỳ đã khoá dựng lại
được bằng `--backfill-from-git` (commit cuối trước 18:10, ghi `backfilled_from`, không đè sổ đã có).
Các mục trong một danh sách thường trùng nhau (cùng chữ số chạm) nên không độc lập — đừng in "trúng
10/10" như bằng chứng. `tests/evaluation/test_prediction_board.py`, `tests/frontend/live-scorecard.test.mjs`.

Vị trí cầu (schema 2, 02-11-2026): mục của 14 danh sách sinh từ cặp vị trí (`best-*`, `bridge-*`, `path-*`) mang
`bridges` (a, b, độ dài; soi đường thêm độ trễ và kỳ gốc), `bridge_total`, và sổ nhúng `draws` — đúng các kỳ cần vẽ.
Trang Live biến số ở hàng "Trước giờ quay" của các danh sách ấy thành nút mở đường cầu qua các kỳ. Cầu được TÍNH
LẠI từ kỳ đã nhúng của chính nguồn (`bridge_rules.find`, cùng lọc theo thứ; soi đường: kỳ gốc = ngày của kỳ tới −
độ trễ, đếm theo ngày lịch) và chỉ gắn khi số cầu tính lại TRÙNG số trang đã in (`bridges` của nhóm, `support_paths_count`); lệch là cả
danh sách không có vị trí, bảng vẫn đủ. Cầu Kèo KHÔNG mang vị trí riêng: đặc trưng "cầu" của nó
(`ml_features._path_support_matrix`) đếm mọi cặp vị trí trong 30 ngày, không phải một cầu cụ thể — đừng gán cho nó
một cặp vị trí "tiêu biểu".
Cầu đang chạy (schema 3, 03-11-2026): theo yêu cầu "bấm hiện vị trí đường cầu đang chạy, thay vì thông tin con số", số
của MỌI danh sách khác (tổ hợp, Cầu Kèo, ML, tác tử, Lô VIP, xiên, bảng mô phỏng) tra `running` của sổ — mọi cầu đang
chạy của trang Cầu LOTO (≥ 3 kỳ, cho số LOTO) và Cầu Đặc Biệt (chạm, ≥ 2 kỳ, cho số Đặc Biệt), theo cặp `{n, lộn n}`;
hai trang in ĐỦ mọi nhóm, và MỌI nhóm tính lại phải trùng số trang in (`prediction_board.running_bridges`). Đó là phép TRA,
không phải lý do danh sách chọn số; khung chi tiết nói đúng như thế. Số ở khối «Dự đoán trong ngày» là nút mở đúng số ấy
trong bảng (`LiveScorecard.reveal`). live.json giữ ngày kỳ vừa quay tới phiên hôm sau, nên khi kỳ ấy đã quay xong mỗi danh
sách có BA hàng theo yêu cầu 05-11-2026 «để tiện tra cứu»: «Trước giờ quay» của kỳ sắp quay, rồi «Trước giờ quay» và «Sau giờ
quay» của kỳ vừa quay (trùng bảng kết quả đầu trang, giữ dấu về/trượt); đang quay thì hai hàng của kỳ ấy. Mỗi hàng ghi kỳ
(«kỳ 05/11 · hôm nay», hôm qua / ngày mai theo giờ VN). Đừng quay lại hai nút chuyển kỳ: 03 → 04-11-2026 bảng tự sang kỳ sắp
quay, mọi số thành «chờ» và chủ dự án báo mất dấu. Sổ hai kỳ tải độc lập; sổ còn được ghi lại tới giờ khoá (sổ 05-11 ghi bốn
lần) nên được tải lại mỗi 10 phút tới khi lần tải đã cách `locks_at` quá 1 giờ, và tải lại hỏng vẫn giữ bản đang hiện. Kỳ sắp
quay bỏ ngày nghỉ của `data/non_draw_days.json` (cùng luật `next_draw_date`); lệnh mở số mang kỳ của nó, kỳ rời bảng thì bỏ.
Chưa có sổ kỳ sắp quay (pipeline tính xong ~18:40, sau kỳ vừa quay) thì hàng ấy là KHUNG CHỜ, không mượn số kỳ nào khác; quá
giờ khoá kỳ ấy mà vẫn không có sổ thì nói là không có. Có sổ thì hàng «Trước giờ quay» ghi giờ ghi sổ (`generated_at`, giờ VN) và
hàng kỳ sắp quay ghi số mục trùng danh sách kỳ vừa quay: tổ hợp gần như phẳng nên Top 10 hai kỳ liền nhau thường trùng 10/10 (sổ
06-11 ghi lúc 18:38 sau kỳ 05-11, cả 100 xác suất Đặc Biệt đều đổi mà Top 10 giữ nguyên) và chủ dự án đã tưởng số bị chép sang.
Khối «Dự đoán trong ngày» (`live-predictions.js`) lấy kỳ sau qua `LiveScorecard.closedDays` (bỏ ngày nghỉ, MỘT lần đọc lịch cho
cả trang); kỳ sau chưa có số thì nói «đang chờ tính», không «chưa có».
Vị trí trên bảng kết quả (03-11-2026): mở một cầu thì hai chữ số nguồn được tô trên bảng `#results` đầu trang Live
CHỈ khi bảng ấy đang hiện đúng kỳ nguồn và đủ 27 ô trùng `draws` của sổ (`boardSlots`); đóng khung, đổi kỳ hay báo lỗi
thì gỡ dấu. Liên kết sang trang soi cầu mang `ngay`, `so`, `vt=AxB` (thêm `thu` cho danh sách theo thứ; soi đường mang
mã `path`), và `bridge_pages.js` chọn sẵn đúng số và đúng cầu ấy rồi tô trên bảng 27 giải của trang. Bảng Đặc Biệt
tuần/tháng/năm KHÔNG hiện được vị trí cầu: sổ 04-11 có 2/1 503 cầu nằm trọn trong 5 chữ số ĐB. Bảng `.tr-number[data-cell]`
dùng chung (Sổ kết quả, trang chủ, kết quả miền) tô vị trí bằng `TraditionalResults.markBridge` (`shared_results.js`; 107 vị trí
suy từ `PRIZES`, nhãn phải trùng `position_bridges.positions()`): Sổ kết quả đọc `?ngay=&vt=AxB` (khung chi tiết cầu trang Live
liên kết tới đó, soi đường dùng kỳ gốc), ô «cầu đẹp nhất» trang chủ tô khi đưa chuột/Tab tới cầu (`data-bridge-a/b`).
Thành tích nhiều kỳ (04-11-2026): `src/evaluation/board_record.py` (bước pipeline ngay sau `prediction_board`) cộng mọi
kỳ có đủ 27 giải vào `data/evaluation/board_record/record.json`; trang Live hiện nó trong khối «Thành tích qua các kỳ đã
quay», MỞ SẴN ngay dưới câu tóm tắt của bảng đối chiếu và tải khi vào trang; bảng chấm từng danh sách thu gọn dưới biểu đồ
(đến 10-12-2026 khối đóng và nằm cuối bảng, cách đầu trang 10 000 px, nên chủ dự án báo không thấy biểu đồ). Chấm theo KỲ trên 20 000 kỳ quay công bằng MÔ PHỎNG — các mục trong một danh sách không độc lập,
nên đừng dùng nhị thức —, p hai phía, Holm trên mọi danh sách; phép kiểm chung cộng mọi danh sách của cùng một kỳ trên
cùng một kỳ mô phỏng. Luật trúng trùng `judge` của trang Live; trung bình mô phỏng phải khớp `base` của sổ
(`tests/evaluation/test_board_record.py`). Hạt giống cố định: tệp chỉ đổi khi có kỳ mới. Câu kết luận in TỪ p của tệp.
Từ 10-12-2026 mỗi danh sách (và cả họ) mang `path`: mục trúng trừ kỳ vọng cộng dồn theo kỳ, cùng dải chọn bừa 95% PHỦ SUỐT
mọi kỳ (phân vị từng kỳ, cắt cùng số đuôi, chọn để 95% đường mô phỏng nằm trọn trong dải), vẽ thành biểu đồ trong khối ấy. Đừng
thay bằng dải từng điểm: đường công bằng nào cũng chạm dải từng điểm 95% sau đủ kỳ, và một đợt sụt trong dải bị đọc là «mô hình
kém đi». Mỗi kỳ quay một dòng rút riêng (`band_picks`, hạt giống theo ngày), không dùng `rng` chính: vẽ dải không đổi p
nào, và kỳ mới chỉ nới dải của kỳ cũ. Rút từ `rng` chung thì mỗi tối một danh sách sát mép có thể bỗng ra ngoài dải ở kỳ đã
qua. Chỉ đếm danh sách ra ngoài dải so với `band_exits_expected`.
`documentation/qa/2026-12-10-duong-trung-cong-don.md`.

## Nguồn kết quả XSMB — một chính, hai dự phòng (13-10-2026)

Theo yêu cầu chủ dự án: nguồn chính `xoso.com.vn`; dự phòng `mketqua.net` rồi
`www.minhngoc.net.vn`, CHỈ gọi khi nguồn chính gặp sự cố (`sources.primary_has_failed`:
không bóc được giá trị nào, hoặc đã quá `PRIMARY_COMPLETE_BY` = 18:40 giờ VN mà còn thiếu ô).
Khi dự phòng được gọi, chỉ dữ liệu dự phòng được hợp nhất — nguồn chính đã hỏng không cầm
phiếu. Ngưỡng đồng thuận là MỘT nhóm ở mọi nơi (`live_sync`, `sync`,
`update-data.yml`, Worker `MIN_AGREEMENT`, `production_audit`, `reconcile_live_canonical`);
hai dự phòng nói khác nhau ở một ô là thế hoà, ô ấy không được xác minh. Năm nguồn cũ đã nghỉ
vì đo trên runner là hỏng (`RETIRED_SOURCE_NAMES`, vẫn được quét riêng tư); đừng thêm lại
nguồn khi chưa đo bằng `diagnose-live-sources.yml`. Bản JS của Worker bị buộc khớp bởi
`test_worker_sources_parity`, `test_source_failover_parity`, `test_worker_snapshot_parity`.

Trước giờ quay, trang live của mọi nguồn vẫn hiện TRỌN kỳ hôm qua (đo 00:37 ngày 13-10-2026).
Nguồn mà mọi giá trị trùng đúng ô của kỳ đã lưu gần nhất bị coi là chưa có gì
(`sources.shows_previous_draw`, lỗi `StalePage`) ở `live_sync` và Worker
— thiếu chốt này, lượt thăm dò đầu khung báo kỳ hôm nay "đã xác minh" bằng số của hôm qua. Worker
lấy kỳ MỚI NHẤT trong ảnh chụp KV, khoá `previous-draw.json` và sổ chuẩn `data/xsmb.json` (khởi
động lạnh); không có gì để so thì không chốt kỳ đủ ô. Sổ chuẩn
(`Lottery.fetch`) bỏ nguồn trùng khít rồi hỏi nguồn kế tiếp, không dừng ở nguồn đầu.
Từ 24-12-2026 bộ bóc đọc NGÀY IN trên trang (`extract_partial_prize_map(text, selected_date)`, bản JS cùng luật): ngày của một
bảng là dòng ngày gần nhất phía trên nó (≤ `BOARD_DATE_LINES` dòng, không vượt bảng trước). Chỉ nhận bảng của ngày được hỏi, kể
cả khi nó còn trống và bảng hôm qua ngay dưới đã đủ; trang chỉ có bảng ngày khác ném `StalePage`; bảng không in ngày thì đọc như
trước và chốt trùng khít vẫn canh. Đừng lấy ngày từ tiêu đề: nó chép lại ngày được hỏi
(`documentation/qa/2026-12-24-ngay-in-tren-trang.md`).

Một hàng giải = dòng nhãn + các dòng NGAY SAU mà mọi mẩu là số ASCII đúng độ rộng của giải;
gặp dòng khác là hết hàng. Trước đó giải 7 (nhãn cuối bảng) vớ số của bảng lô tô, ô chọn tháng
hay liên kết ngày khi chưa quay — lỗi "trùng lặp giải 7". Mẫu trang thật: `thuc_*` trong
`tests/fixtures/prize_pages.json`. Chi tiết: `documentation/operations/live-worker.md` mục 6.

`update-data.yml` có ba chặng: `canonical` (chốt và commit kết quả chuẩn) → song song
`publish-results` (dựng trang chủ/sổ kết quả/soi cầu vị trí rồi triển khai Pages, không commit)
và `update` (pipeline đầy đủ); `deploy-pages` chờ CẢ HAI nên bản đầy đủ luôn triển khai sau cùng.
Sau `update`, job `reconcile` chạy kiểm toán nghiêm ngặt rồi ghi ảnh chụp chuẩn lên nhánh `live`, không đè kỳ mới hơn: trong giờ
quay nhánh ấy đang giữ kỳ hôm nay. Lượt `live_verified` gọi `sync.py --cutoff 00:00` (12-10-2026 quay khống 3 phút vì mốc
18:35); khi kỳ hôm nay đã có dự báo kỳ sau (`finalized`) nó bỏ `publish-results` và `update` nhưng VẪN
triển khai Pages và hậu kiểm lại. Đừng gộp lại thành một job: trang chủ khi ấy chờ ~5 phút
pipeline. Job vừa đóng gói vừa triển khai Pages phải thử lại một lần sau 15 giây (31-12-2026): GitHub có khi chưa thấy gói vừa
tải lên, tháng 12 hỏng 21/198 lần mà `continue-on-error` che hết. Chỉ `publish-results` được che, vì `deploy-pages` cùng lượt
triển khai lại (`tests/repo/test_pages_deploy_retry.py`). Điều kiện `if:` của các job được ĐÁNH GIÁ (kể cả `success()` ngầm định) trong
`tests/repo/test_finalization_timing.py`; xem `documentation/operations/scheduling.md`.
Lưới an toàn của nó (31-12-2026) là tám mốc cách nhau 3 giờ, thay cho `daily_update.yml`, `watchdog.yml` và chín mốc dồn trong 96
phút. Mỗi mốc hỏi `scripts/ops/finalization_due.py`: thiếu kỳ, thiếu dự báo kỳ sau hoặc nhánh `live` chưa đối soát thì chạy đủ,
không thì thoát. Sổ đã có kỳ hôm nay thì kỳ đích là hôm nay dù chưa tới 18:35: trước đó một lượt rơi vào 18:18–18:35 tính lại cả
pipeline cho kỳ hôm qua. Dự đoán hằng ngày (`run_daily_prediction.py`) là một bước của pipeline; mã 3 «chưa có kỳ để dự đoán»
không phải lỗi.
Lịch `live-results.yml` (11-12-2026): 24 dòng cron, mỗi dòng MỘT giờ cố định. Lịch GitHub trễ 14–17 giờ đã đẩy chín
mốc cũ ra sau giờ quay hai tối liền; đừng gom lại thành vài mốc trong ngày. Lượt tới khi `data/xsmb.csv` đã có kỳ hôm nay
thoát trước khi thăm dò (`tests/repo/test_live_results_schedule.py`). Bộ lập lịch ngoài gọi `workflow_dispatch` với token
chỉ Actions: write; không workflow nào nhận `repository_dispatch`, thứ cần token Contents: write.

## Vietlott `vietlott/` — mã của VLA

Vietlott là mã của VLA (chủ dự án nhắc lại 25-11-2026). Kho VLM đã bỏ hẳn: KHÔNG còn yêu cầu nào đối với VLM — không giữ
tương thích với kho ấy, không chờ tách trang, không đưa bản vá về đó; sửa mã ở `vietlott/` như mọi mã VLA khác, cùng kỷ luật
kiểm thử. Thư mục giữ bố cục gói riêng (`pyproject.toml`, `src/vietlott_engine`, `src/vlm`, bộ kiểm riêng) vì lý do kỹ
thuật; chữ `vlm` trong tên gói, lệnh và tệp workflow chỉ là tên. Chạy:
`cd vietlott && python -m pip install -e ".[dev,crawler]" && python -m pytest`. Workflow ở `.github/workflows/vlm-*.yml`
(`working-directory: vietlott`, cache tiền tố `vietlott/`) KHÔNG triển khai Pages (`tests/repo/test_vietlott_engine_layout.py`).
Luật phải giữ:

- Trang Vietlott (`src/pages/build_vietlott_results.py`): bảng giải ĐÚNG mã kỳ (khuyết in "—", không mượn kỳ trước); KHÔNG
  in `source`, `source_url`, `official_url` hay cảnh báo nhắc tên nguồn (`tests/pages/test_vietlott_results.py`); câu kết
  luận ngẫu nhiên và mọi mốc in TỪ engine (`randomness_summary`, `coverage_summary`, `prize_coverage`), không viết cứng;
  kết luận e-value dùng ngưỡng HỌ 7/α = 140 (`family_signal`). `vietlott-results.yml` không gọi mạng.
- API mặc định an toàn: CORS đóng và nằm NGOÀI middleware xác thực; `VQE_API_TOKEN` bắt mọi lệnh ghi, kể cả ba GET làm mới
  dự báo và mọi `?record=` mà FastAPI đọc là True; không token thì lệnh ghi khác trang bị 403; chỉ nghe `127.0.0.1`
  (`vietlott/tests/test_api_security.py`).
- Benchmark số khớp H (`PROTOCOL` đăng ký 13-10-2026): đừng sửa `PROTOCOL` rồi gọi test là độc lập — đăng ký giao thức mới;
  H ≥ 4 chỉ báo cáo, không dùng để đề bạt; chấm ĐÚNG vé đã phát (`Law.top(PUBLISHED_TOP_N)`, legacy là 6 số π cao nhất).
- Vé công bố `coverage-v1/v2`: năm vé rời nhau; xác suất TỪNG vé không đổi — đừng nói "tăng xác suất trúng"; lần ghi theo
  luật cũ giữ luật cũ (không chấm lại kỳ cũ bằng quy tắc mới).
- Lớp meta của hệ ba tác tử (`vlm.multi_agent.meta`, chính sách `POLICY` = 2, 08-12-2026): hỗn hợp Bayes η = 1 có fixed-share
  (`SHARE` = 2·10⁻⁴) trên 3 tác tử × 7 nhiệt độ, phân phối nền giữ ½ trọng số ban đầu; chấm và cập nhật từ trọng số ĐÃ KHOÁ trong
  dự báo. Cận `fixed_share_bound`: không kém nền quá ln 2 + (T − 1)·(−ln(1 − SHARE)) nat. Đừng quay lại Hedge chiết khấu, sàn
  trọng số hay nhiệt độ argmin: bản cũ thua nền 2,8 log₁₀/1 000 kỳ trên Mega, bản mới 0,19. Đổi `TEMPERATURES`, `SHARE`,
  `UNIFORM_PRIOR` thì tăng `POLICY`: nó nằm trong mã chính sách live (đuôi `-meta-v…`) của sản phẩm có bộ số, nên bằng chứng live
  bắt đầu lại; Max 3D/Max 3D Pro không có hệ ba tác tử và giữ nguyên mã. `documentation/qa/2026-12-08-meta-learner-vietlott.md`.
- `bayes_mixture` (checkpoint ML version 5): đừng thay bằng Dirichlet đầy đủ. Challenger `vlm.forecast.patterns` mặc định
  TẮT, khoá tuỳ chọn — đừng tăng `VERSION` vì nó; muốn bật mặc định phải qua phép đo trước.
- Keno/Bingo18: bản sao chỉ nhập qua cổng hồ sơ `product_store._vet_fast_mirror` (lệch một kỳ là loại cả lượt). Đồng bộ
  dừng ở khoảng hở mã kỳ đầu tiên sau kỳ đã lưu; khoảng hở chưa đăng ký vẫn chặn và vẫn đỏ. Khoảng đã kiểm là không có ở
  mọi nguồn engine đọc thì đăng ký vào `vietlott/data/seed/known_gaps.json` (mục `additions` ghi ngày và tệp đã kiểm):
  khoảng nằm TRỌN trong đó được vượt cả ở biên (`crossed_known_gaps`) lẫn trong lịch sử, chỉ trùng một phần thì vẫn chặn.
  Đến 17-12-2026 tệp ấy chỉ được đọc cho khoảng hở lịch sử, nên 48 phút thiếu đầu ngày 17-12 kẹt Keno/Bingo18 ở 16-12 và
  workflow đỏ 27 lượt. Bản sao Bingo18 phải giữ THỨ TỰ QUAY (26-12-2026): từ kỳ 202547 bản sao xếp ba mặt tăng dần. Đoạn ≥ 30 kỳ
  có ba mặt khác nhau cùng một thứ tự sắp xếp là đoạn mất thứ tự (`product_store.order_lost_ids`; thứ tự thật dài nhất 8 kỳ),
  không bao giờ nhập: `bingo18_tests` kiểm từng vị trí. Từ 31-12-2026 kỳ trong đoạn ấy chỉ vào kho qua `mirror_ordered`: ba mặt
  phải trùng ở CẢ bản sao lẫn kho thứ hai, thứ tự lấy từ nhãn của kho thứ hai đã trùng thứ tự ≥ 2 000 kỳ, không lệch kỳ nào.
  Kỳ không nơi nào còn thứ tự thì bỏ qua và ghi `continuity.order_lost_gaps`, đừng đăng ký nó vào `known_gaps.json`
  (`documentation/qa/2026-12-26-bingo18-mat-thu-tu-quay.md`). Keno có thêm nguồn trực tiếp `nhanaz_live` (chủ dự án duyệt nới luật 26-12-2026):
  sau bản sao, từng nhãn nguồn của kho thứ hai được nhận khi trùng ≥ `SECONDARY_TRACK_RECORD_MIN` = 2 000 kỳ đã xác minh
  (sổ chính thức + bản sao đã qua cổng), ≥ 50 kỳ trong 31 ngày gần nhất, không lệch, không trùng mâu thuẫn. Chỉ Keno. `vlm.updates.runner` ghi thông điệp của báo cáo đồng bộ (`SourceResultError`), chỉ ngoại lệ khác
  mới ghi tên lớp: bảng tóm tắt workflow phân loại lỗi theo chuỗi ấy (`documentation/qa/2026-12-17-khoang-ho-keno-bingo18.md`).
- Cổng của `vlm-results.yml` (31-12-2026): job `due` đọc `next_attempt` mà lượt trước để lại và bỏ lượt hẹn giờ khi chưa sản phẩm
  nào tới giờ. Ngoài khung quay giờ hẹn là 2 giờ và dừng ở đúng lúc khung quay mở hay kỳ đến hạn (`schedule.next_poll`), nên đừng
  đổi nhịp mà bỏ hàm ấy. Lượt có việc chạy `--force` để bảy giờ hẹn không trôi khỏi nhau. Lượt hỏng bỏ mọi giờ hẹn
  (`updates_due.py --forget`): thiếu bước ấy, lượt xanh vì «chưa tới giờ» cắt mất chuỗi đỏ mà `overdue-alarm.yml` đếm. Vừa commit
  dữ liệu thì nó gọi `vietlott-results.yml` qua API.
- `vlm-update --once` thoát 0 khi mọi sản phẩm ổn, 3 khi còn chờ nguồn, 1 khi mã hỏng (31-12-2026). `vlm-results.yml` chỉ đỏ với mã
  khác 0 và 3; sổ trễ thật thì `overdue-alarm.yml` đỏ sau 12 giờ. Đừng gộp lại thành một mã: 266 lượt đỏ liền vì một nguồn
  Bingo18 che mất mọi lỗi khác (`documentation/qa/2026-12-31-tinh-gon-workflow.md`).
- Nguồn KHÔNG được sửa kỳ đã lưu, ở cả ba đường đồng bộ (Mega/Power/Lotto, Keno/Bingo18, Max 3D/3D Pro/4D): chỉ
  `--full` từ vietlott.vn chính thức được sửa; `auto` bỏ nguồn mâu thuẫn (Mega/Power/Lotto bỏ KỲ mâu thuẫn, vì `auto`
  ghép kỳ của nhiều nguồn vào một lô; quyền sửa xét theo nhãn `source` của từng kỳ, `pipeline.conflicting_draws`). Đến
  05-11-2026 đường Max 3D ghi đè lặng lẽ (`tests/test_product_sync_conflicts.py`), đến 15-11-2026 `--full` từ nguồn khác
  ở đường Mega/Power/Lotto cũng vậy (`tests/test_crawler.py`). Tệp trạng thái ghi qua `core.products.write_text_atomic`.
- Lịch quay chặn mã kỳ lệch (14-12-2026): Mega/Power/Lotto chỉ nhận kỳ hợp `crawler.plausibility` (thứ có quay; hiệu mã kỳ ≤
  số lượt quay theo `GameSpec` giữa hai ngày). `auto` lấy ứng viên ĐẦU TIÊN HỢP LỊCH của mỗi mã kỳ, neo vào kỳ đã lưu;
  `SyncPipeline` loại kỳ trái lịch (`implausible_ids`), trừ `--full` có thẩm quyền. Ngày 04-12 xskt đánh số kỳ 04-12 thành
  #1598, sổ lệch #1598–#1600 và mất kỳ 11-12. Trang xskt tự mâu thuẫn ở kỳ ĐÃ LƯU (≤ `since_id`) chỉ ghi `rejected`, ở kỳ cần
  lấy vẫn làm nguồn hỏng (15-12-2026). Đừng nới luật cho fixture: fixture dùng ngày quay thật. Ngoại lệ DUY NHẤT của
  «nguồn không sửa kỳ đã lưu» khi vietlott.vn không với tới là `vietlott/data/seed/corrections.json`: mỗi mục ≥ 2 nguồn độc
  lập kèm địa chỉ và ngày kiểm, cả dãy hợp lịch; `replay_results` áp trước VÀ sau khi đọc nhật ký, chỉ sửa kỳ đã có, không
  đè kỳ nhãn `vietlott`, ghi nhật ký và xoá jackpot cũ. Đừng sửa thẳng nhật ký hay cache. Sổ dự báo thống kê chấm phiếu với
  kỳ quay ĐÚNG ngày `target_draw_time` (mã kỳ chỉ dùng khi ngày khớp; kỳ trước ngày đích không bao giờ chấm), bảng thành
  tích đếm một phiếu mỗi giờ quay đích. Bảng đối chiếu của trang Vietlott (`vlm.web.dashboard.target_draw`) theo CÙNG luật,
  mỗi kỳ một phiếu (phiếu ghi sớm nhất), giữ kỳ của mọi ngày đích kể cả ngoài 40 kỳ gần nhất, và in «Phiếu ghi #…» khi mã kỳ
  trên phiếu khác kỳ được chấm (`tests/test_draw_corrections.py`, `vietlott/tests/test_vlm_dashboard.py`,
  `documentation/qa/2026-12-14-so-mega-lech-ma-ky.md`).
- Triển khai Pages (18-11-2026): `vietlott-results.yml` đóng gói `docs/` của nhánh mặc định MỚI NHẤT và NHƯỜNG khi XSMB
  đang chốt kỳ (sổ chuẩn có kỳ D, chưa có dự báo kỳ sau D; trần 60 phút), vì trang `publish-results` vừa triển khai chưa
  có trong git và mọi lần triển khai tải lên nguyên `docs/` — ngày 18-11 nó đè trang kết quả mới bằng trang hôm qua 2,5 phút
  (`scripts/ops/pages_deploy_window.py`, `documentation/operations/scheduling.md`). Từ 09-12-2026 `regional-results.yml`
  qua đúng hai bước ấy; workflow triển khai Pages mới phải qua cửa sổ hoặc được khai tên trong
  `tests/repo/test_pages_deploy_window.py`. Sổ đăng ký mô hình XSMB không chép
  engine: engine giữ sổ riêng, gộp vào thì lỗi bên này chặn được pipeline bên kia.
- Học chuyển giao Max 3D ↔ Max 3D Pro (`vlm.forecast.transfer`, 25-11-2026): mỗi sản phẩm trộn fixed-share (tốc độ chuyển
  CỦA ENGINE, không chỉnh) giữa luật riêng của engine và cùng `Component` học kỳ của cả hai sản phẩm theo thời gian; chấm theo NGÀY
  (kỳ cùng ngày không thấy nhau). Hồi cứu Max 3D +2,92 log10 so với luật riêng (z 3,15), Max 3D Pro −0,02; cận tất định
  `fixed_share_bound`. CHẠY BÓNG: không đổi luật engine, checkpoint hay e-value; sổ tiến cứu `transfer-ledger.jsonl` chỉ nối thêm,
  chấm kỳ sau `REGISTERED_ON` (25-11-2026); đổi luật thì tăng `VERSION` VÀ dời `REGISTERED_ON` tới ngày chưa quay. Dòng sổ chỉ ghi khi
  kỳ của MỌI sản phẩm đã đủ tới ngày ấy (`final_through`, mã kỳ liền mạch): ghi sớm thì kỳ sản phẩm kia về muộn để lại dòng sai luật
  vĩnh viễn. Mỗi dòng mang `engine_fingerprint` (dấu vân tay HÀNH VI của `Component` trên dãy giả lập cố định): engine đổi thì sổ ngừng
  ghi; `eligible` cần cả `ledger_consistent` lẫn `engine_consistent`. Luật gộp dùng tham số THEO KỲ của Max 3D trên dòng gộp ≈ 312
  kỳ/năm (theo thời gian chuyển ≈ 5 năm/lần): đó là luật v1, đừng nói nó «chuyển như engine». BOCPD Dirichlet
  (bộ máy XSMB) thua tilt thưa của engine trên Max 3D: đừng thay. `documentation/research/2026-11-25-hoc-chuyen-giao-max3d.md`.
- Crawler cũ `src/vietlott_results.py` đã nghỉ; kho lưu trữ `data/vietlott/` (sqlite, không mã nào đọc) đã gỡ 01-12-2026 và
  `tests/repo/test_data_layout.py` chặn nó quay lại. Dữ liệu Vietlott nằm ở `vietlott/data/`.
- `multi-agent-summary.json` được commit, nên làm mới trên CÙNG dữ liệu phải giữ nguyên tệp. Phép so ở
  `service._publish_multi_agent_summary` bỏ qua `generated_at` và nhiễu dấu phẩy động (`_same_up_to_float_noise`,
  ngưỡng 10⁻⁹): `np.exp`/`np.dot` lệch bit cuối giữa các CPU của runner, và tuần 03 → 10-11-2026 có 40/64 commit chạm
  tệp chỉ mang kiểu lệch ấy. Chỉ số thực được nới; số nguyên, khoá, độ dài danh sách phải trùng tuyệt đối.

- Ân hạn đăng kết quả (15-12-2026): thiếu ĐÚNG kỳ vừa đến hạn là `publication_pending` tới giờ chốt + 90 phút
  (`vlm.updates.schedule.PUBLICATION_GRACE`), runner vẫn thăm dò 5 phút, CLI không đỏ; thiếu kỳ cũ hơn hay quá hạn vẫn
  `behind_schedule`. Đừng rút ân hạn về 0: nguồn dự phòng đăng 18:45–19:45 nên tối nào cũng đỏ, và đỏ thật (sổ Mega lệch
  mã kỳ 11 → 13-12) lẫn vào đó. Trạng thái mới phải vào bảng tóm tắt của workflow
  (`documentation/qa/2026-12-15-an-han-dang-ket-qua-vietlott.md`).
- Nghỉ Tết (24-12-2026): Mega, Power, Max 3D, Max 3D Pro không quay ngày cuối năm âm lịch và mùng 1, đúng ở mọi Tết
  2017–2026; Lotto 5/35, Keno, Bingo18 quay mọi ngày. Hỏi CHỈ qua `vietlott_engine.forecast.schedule.draws_on` (kỳ đích, kỳ
  phải có, nhịp thăm dò, báo cáo khoảng hở). Kỳ thật rơi vào ngày đã khai nghỉ vẫn được nhận
  (`vietlott/tests/test_tet_closure.py`).
- Lịch `vlm-results.yml` (08-12-2026): 48 dòng cron, mỗi dòng MỘT giờ cố định, cách nhau 30 phút suốt 24 giờ. Mỗi dòng
  cron của GitHub giữ tối đa một sự kiện chờ, nên dòng khớp dày đặc chỉ nổ khoảng một lần mỗi chu kỳ trễ (10–13 giờ):
  hai dòng cũ (`*/10` + hằng giờ đêm, 109 mốc/ngày) chỉ nổ ~3 lần/ngày. Đừng quay lại `*/N`; muốn đúng giờ thì dùng bộ lập
  lịch ngoài (`documentation/operations/scheduling.md`, `tests/repo/test_vietlott_page_refresh.py`).

Số đo, lý do và lịch sử từng điểm: `documentation/architecture/claude-md-chi-tiet.md`, mục «Vietlott».

## Phòng thử thách mô hình `src/research/vla/` và Lô VIP

- `src/research/vla/` là KHUNG THÁCH ĐẤU, ngoài pipeline (03-10-2026 không hơn hằng số, không thắng ML production). Ý tưởng
  mô hình mới phải qua `scripts/research/benchmark_probability_models.py` (kèm `--power-check`) trước; chỉ đề bạt khi thắng
  CẢ hằng số LẪN mô hình đang chạy.
- Lô VIP (`src/forecast/multi_hit_*`, trang `docs/lo-vip-nhieu-nhay.html`): năm con là DỰ BÁO KỲ SAU của mô hình CỦA KHỐI
  đang chạy (`WalkForward.forecast`) — đừng học lại trên mọi kỳ để công bố; kỳ dự báo bỏ `known_non_draw_days`, đặc trưng
  lịch tính theo đúng ngày quay. Không vào tổ hợp xác suất.
- Mọi xác suất, mức tin và câu "hơn / không hơn / chưa kết luận" in TỪ số đo (`vip.json`, `benchmark.json`) — đừng viết
  cứng, đừng viết "tỉ lệ cao"; cặp xiên 2 chỉ được nói "chưa có bằng chứng". Thước theo KỲ: kỳ "đạt" khi ít nhất một trong
  năm con về ≥ 2 nháy, so với `multi_hit_vip.any_multi_chance(5)` và chọn bừa cùng kỳ.
- `benchmark.json` là phép kiểm MỘT lần, đóng băng ở `SECOND_ROUND_UNTIL` (12-10-2026): đừng dời ngày ấy hay đo lại trên cửa
  sổ trượt; muốn kiểm kỳ mới thì đăng ký phép kiểm tiến cứu mới. Đổi khuôn `vip.json` (`MEASURE_VERSION`) không mở lại phép
  kiểm ấy (`BENCHMARK_VERSION` riêng).
- Mức tin đo lại mỗi ngày dùng p luôn hợp lệ (e-process, `multi_hit_report.anytime_p`), CHỈ trên kỳ sau ngày chốt của mô
  hình đang in (`FROZEN_AT`); walk-forward hồi cứu chỉ là mô tả. Mô hình ngang chọn bừa — đừng "sửa" bằng mô hình phức tạp
  hơn khi chưa qua benchmark. Top-5 Đặc Biệt 7,0% cũ là lỗi làm trơn PMI — đừng trích như tín hiệu.
- `tests/forecast/test_multi_hit_page.py` dựng lịch sử có cài tín hiệu để trang PHẢI nói "hơn".

Số đo và lịch sử: `documentation/architecture/claude-md-chi-tiet.md`, mục «Phòng thử thách mô hình».

## Kho tri thức và lời giải thích — 13-10-2026

`src/forecast/knowledge_base.py` (kiến trúc: `documentation/architecture/2026-10-13-he-suy-luan-va-tu-hoc.md`)
lấp phần "tự bổ sung tri thức" của yêu cầu hệ suy luận/tự học; phần bầu chọn có trọng số và tự chỉnh
trọng số ĐÃ có ở `online_learning` (Hedge hai trí nhớ, cổng đề bạt), đừng dựng bản thứ hai. Luật trễ
"a về → b về kỳ sau" được khai phá mỗi `DISCOVERY_EVERY` = 30 kỳ, ĐÓNG BĂNG khi đăng ký (định nghĩa,
ngày, số trong mẫu) và chỉ chấm trên kỳ SAU ngày đăng ký bằng e-process; "có bằng chứng" khi e đạt
ngưỡng GHI LÚC ĐĂNG KÝ: lô k được α·6/(π²k²) (`batch_alpha`), tổng mọi lô ≤ α. Đừng quay lại ngưỡng
N/α theo số luật hiện có: lô k bị xét ở α/k, tổng điều hoà không bị chặn; chỉ số lô đếm tiếp qua thí
nghiệm đã nghỉ (`batches_spent`). 15 họ của `confidence_matrix` vào kho là ẢNH CHỤP (p tính lại mỗi ngày
trên lịch sử dồn), không bao giờ "có bằng chứng"; Holm trên mọi họ chỉ phân loại. Lift trong mẫu không bao giờ là bằng chứng. Bộ nhớ ngữ cảnh (cosine, bỏ
30 kỳ chồng cửa sổ) kém hằng số trên 1 000 kỳ (z = −11,2) nên CHỈ là thông tin mô tả trong lời giải
thích, không vào tổ hợp. `explain()` in đúng xác suất đã công bố; nền + Σ đóng góp = hỗn hợp Hedge
(`tests/forecast/test_knowledge_base.py` canh). Bước pipeline chạy sau `online_learning`, `confidence_matrix` và `multi_hit_report`.
Đổi bất kỳ tham số nào trong `rule_config()` (kể cả `VERSION`, `HORIZON`, lưới cược) thì `carry_over`
cất nguyên lô cũ vào `retired` — KHÔNG chấm lại bằng luật chấm mới — và đăng ký lô mới ngay.
Ngân sách α (`alpha_budget`) chốt khi tạo kho: đổi `ALPHA` trên kho đã có bị `run` từ chối.

## Tạo dàn, Xu hướng Đặc Biệt, Dàn Đặc Biệt theo phương pháp — 21-12-2026

Ba trang bóc tách từ một trang tạo dàn số công khai theo yêu cầu chủ dự án; trang xuất bản không nêu tên trang ấy. Thiết kế
và các chỗ cố ý làm khác: `documentation/architecture/2026-12-21-tao-dan-xu-huong-phuong-phap-dan.md`.

- `tao-dan.html` (`soi_cau.number_sets`, `build_number_tools`, `templates/number_tools.js`): mười thẻ lọc, ghép, mức, 3D/4D,
  xiên, loại theo thống kê. Phép tính tập chạy trong trình duyệt; dàn mẫu và tiêu chí đọc sổ dựng bằng Python, và phép kiểm
  buộc JS khớp phép vét cạn lẫn bản Python. Chỉ có ô Thêm thì kết quả chỉ gồm số đã thêm (trang tham chiếu trả cả 100 số).
- `xu-huong-dac-biet.html` (`stats.special_trend`, `build_special_trend`, `templates/special_trend.js`, `?ky=`): số kỳ chưa về
  đếm trên TOÀN sổ, không dừng ở mép bảng; trung bình không xuất hiện = (số kỳ − số lần về) ÷ (số lần về + 1). Thẻ «Gan theo vị
  trí» của `thong-ke.html` dùng cùng định nghĩa.
- `dan-dac-biet.html` (`forecast.special_methods` ghi `data/forecast/special_methods/latest.json`, bước pipeline sau
  `cage_bayes`; `build_special_methods`, `templates/special_methods.js`, `?pp=`/`?muc=`): mười hai phương pháp chọn dàn hai số
  cuối Đặc Biệt, chấm ĐI TIẾN từ kỳ thứ 365 (mỗi kỳ chỉ đọc kỳ trước nó; phép kiểm đổi một kỳ giữa sổ và buộc mọi điểm trước
  nó giữ nguyên). p chính xác so với chọn bừa cùng cỡ dàn; Holm riêng cho số lần trúng và cho chuỗi trượt trên 67 cặp phương
  pháp × cỡ dàn; câu kết luận in TỪ hai họ p ấy. Số đo 21-12-2026: không cặp nào khác chọn bừa. Dàn là MÔ TẢ: không vào tổ hợp
  hay sổ đăng ký mô hình. Từ 24-12-2026 mười hai dàn cỡ `DEFAULT_LEVEL` = 36 là danh sách `special-methods` của sổ phỏng đoán
  (`prediction_board`) để trang Live CHẤM chúng từng kỳ; trang và sổ lấy số từ cùng `special_methods.next_numbers`. Mục Đặc
  Biệt mang `name` là một DÀN: trang Live hiện đủ các số (`setPanel`), không tra cầu đang chạy, và đếm trùng theo con số chứ
  không theo nhãn. Đổi định nghĩa một phương pháp, `LEVELS` hay `START` thì tăng `VERSION`. Hoà điểm xếp theo số nhỏ hơn, trên
  điểm làm tròn 9 chữ số.
- Bảng 15 bộ số (`#sp-bo`, `renderFamilies` của `stat_pages.js`, 22-12-2026) trên `cau-giai-dac-biet.html` và
  `cap-lon-loto.html`: cửa sổ 7–100 kỳ và số kỳ chưa về lùi từ kỳ CUỐI của dải đang chọn, trên toàn sổ trước đó; cỡ bộ 4 hoặc
  8 số nên luôn in cạnh «Mức chọn bừa». Quy tắc màu cho ô `.sp-table` phải mang đủ `table.sp-table.sp-grid-lines.sp-crosshair`,
  nếu không quy tắc sọc hàng chẵn thắng và nửa số ô mất màu nhiệt (`tests/web/test_stat_heat_browser.py`).

Kiểm chứng: `documentation/qa/2026-12-21-tao-dan-xu-huong-phuong-phap-dan.md`, `documentation/qa/2026-12-22-thong-ke-15-bo-so.md`.

## Phương pháp "tổng – bóng – chạm" của chuyên mục bài dự đoán — 05-10-2026

`src/soi_cau/digit_sum_rules.py` hệ thống hoá năm quy tắc của loạt bài tuần (đầu/đuôi Đặc Biệt từ tổng
2 số cuối/đầu ĐB và bóng; chạm từ tổng 2 số cuối giải nhất; lô cặp G5; song thủ G2–G1), khớp
TỪNG con số in trong bài (`tests/soi_cau/test_digit_sum_rules.py`). Loạt bài hằng ngày không tái lập được.
Kiểm 4 225 kỳ: cả năm ngang chọn bừa; "nổ như dự đoán" là do chấm theo khung (đầu ĐB cả tuần chọn
bừa cũng nổ 78,4%). Chúng là MÔ TẢ, không vào tổ hợp xác suất. Mốc chấm LOTO là xác suất CÓ
ĐIỀU KIỆN theo số con đã về ở kỳ ấy, p Poisson-nhị thức, Holm cho năm quy tắc — khớp từng số với bộ
`xsmb_methods` chủ dự án gửi. `src/research/digit_sum_hypothesis.py` là phép kiểm TIẾN CỨU đã đăng ký
05-10-2026 (từ kỳ 06-10, 180 kỳ, α = 0,01 sau Holm), sổ cái `data/research/hypotheses/digit_sum_rules.csv`
giữ lần ghi đầu; KHÔNG sửa tham số. Chi tiết:
`documentation/research/2026-10-05-phuong-phap-bai-du-doan.md`; kỹ năng `soi-cau`.

## Độ tin cậy dự báo — hiệu chỉnh đa kiểm, không phải hậu nghiệm thô

`src/evaluation/confidence_matrix.py` dựng Confidence Score ba tầng (High: cả Bayes,
Markov, cầu > 85%; Medium: hai trong ba ≥ 60%; còn lại Low/Noise) và
`build_confidence_page.py` in ra `docs/do-tin-cay.html`. Tin cậy của một thành
phần là tỉ lệ lịch sử CÔNG BẰNG mà tín hiệu mạnh nhất của cả họ còn yếu hơn
nó. Đừng thay bằng hậu nghiệm từng con: con cao nhất trong 100 con của một lịch
sử ngẫu nhiên đạt hậu nghiệm > 99% ở 60% lịch sử.

Phân phối null 10 000 lịch sử nằm ở `data/evaluation/confidence/null_quantiles.json`,
tính lại khi số kỳ trôi quá 2% hoặc `STAT_VERSION` đổi (~8 phút, 4 lõi). Đổi
định nghĩa thống kê nào trong `stats()` thì PHẢI tăng `STAT_VERSION`. Phân vị
lưu ĐỦ độ chính xác: làm tròn 7 chữ số từng thổi tin cậy cầu Đặc Biệt từ
50,7% lên 66,5% vì cả khối giá trị hoà bị đếm là "nhỏ hơn".

## Bảng có điều kiện "hôm trước → hôm sau" — 31-10-2026

`stats.conditional_matrices` là bản DUY NHẤT (cặp kỳ đúng +1 ngày lịch); `statistical_matrices._conditional_tables`
gọi lại nó. Mỗi bảng 100 × 100 ô, hàng Đặc Biệt chỉ ~42 kỳ, nên tỉ lệ thô ở đầu bảng là ô may mắn nhất
(dữ liệu thật 21/40 = 52,5%, nền 23,8%; lịch sử công bằng giả lập 53,4%). Mỗi ô mang `baseline_rate`, `posterior_rate`
(Bayes thực nghiệm, MỘT κ chung cho cả bảng — κ riêng từng hàng vẫn để ô 30,6% trên lịch sử không có gì), p một phía
và q BH trên MỌI ô đã kiểm; bảng xếp theo p. Từ 25-12-2026 MỌI bảng «A → B» (ba bảng này, `research.conditional_nextday`, độ trễ
`number_dynamics.lag_dependency_table`, `markov_stats`) đi qua một hàm, `cell_evidence`: κ chỉ được HỌC khi bảng có ô q < 0,05,
chưa có thì mọi ô bằng ĐÚNG mức nền. Đừng truyền độ co đặt tay: pipeline từng truyền 60 nên trang Dự đoán kỳ tới in 31,4% cho một
ô ngang nền 23,4% (`documentation/qa/2026-12-25-do-tin-lo-vip.md`). Trang in tỉ lệ thô CẠNH mức nền, ước lượng sau co và q, câu đọc bảng
từ `reading_note` (`DISPLAY_COLUMNS`) — cả hai ở `stats.conditional_reading`, mô-đun chỉ cần pandas, để
workflow chỉ dựng trang không phải cài `ingest`/scipy (`test_every_workflow_installs_what_its_python_scripts_import`). Đừng xếp lại theo `conditional_rate` và đừng gọi một ô "đáng tin" vì cỡ mẫu
≥ 10. q mới là công cụ phát hiện; `posterior_rate` là ước lượng thận trọng
(`documentation/research/2026-10-31-ra-soat-xac-suat-toan-kho.md`, `tests/stats/test_conditional_matrices.py`).
Bảng xếp hạng phía trang dùng `sort_values(..., kind="stable")`: quicksort của numpy xếp dòng hoà theo lệnh vector
của CPU, nên CI và máy khác in thứ tự khác nhau.

## Top LOTO và giả thuyết "đuôi nóng"

Top LOTO (tệp top-4/8/10 và trang chủ) chọn qua `pick_diversity.diversified_order`:
tối đa 3 con cùng đuôi, xác suất không đổi. Ngày 28-09-2026 cả 10 con đuôi 4 vì đặc
trưng `tail_freq_7d` của mô hình cầu kèo — mười con cùng đuôi gần như là MỘT lần đặt.

`src/research/hot_tail_test.py` là phép kiểm TIẾN CỨU đã đăng ký ngày 28-09-2026 (từ kỳ
29-09, 180 kỳ, một phía α = 0,01). KHÔNG sửa tham số của nó: muốn đổi thì đăng ký giả
thuyết mới với ngày bắt đầu mới. Sổ cái `data/research/hypotheses/hot_tail.csv` giữ lần ghi đầu.
Chi tiết: `documentation/research/2026-09-28-duoi-4-va-gia-thuyet-duoi-nong.md`.

## Soi cầu vị trí — đúng luật của trang tham chiếu, kèm kiểm chứng

`src/soi_cau/position_bridges.py` dò cầu trên 107 vị trí chữ số (ĐB 0–4 … G7 99–106),
`build_position_bridges.py` in `docs/soi-cau-vi-tri.html` và ô "cầu đẹp nhất"
cạnh bảng LOTO ở trang chủ (cột `.tr-day-extra` của `render_result_board`). Luật
đã đối chiếu từng con số với trang tham chiếu ngày 29-09-2026 và bị ghim trong
`tests/soi_cau/test_position_bridges.py`: lộn thì CỘNG GỘP nháy của cả hai chiều; cầu
chạy theo KỲ QUAY; số kép chỉ là một số — số bóng (44 → 99) chỉ HIỆN kèm, tính nó
vào phép trúng thì ra 64 cầu thay vì 43. Bản JS (`templates/position_bridges.js`)
tính lại cho mọi tham số và phải ra đúng từng cầu như bản Python —
`tests/frontend/position-bridges.test.mjs` so tám bộ tham số.

Cầu dài KHÔNG trúng nhiều hơn: trên 4 217 kỳ, cầu LOTO đã chạy ≥ 10 kỳ trúng tiếp
39,2% so với kỳ vọng 40,5%; nhiều cầu cùng báo một cặp cũng không hơn. Trang in
kết luận ấy TỪ SỐ ĐO (`verdict`), đừng viết cứng. Đừng thêm "điểm tin cậy" theo độ
dài cầu. Thứ tự ô "đẹp nhất" là quy tắc tự đặt (độ dài, rồi số cầu cùng báo).

### Cầu theo đường (`path_prob`, trang `soi-path-*`) — Bayes thực nghiệm, 16-10-2026

Xác suất kỳ tới của một đường cầu KHÔNG phải tỉ lệ lịch sử của nó (lời nguyền người thắng khi chọn top 300 từ hàng nghìn
cầu). `fit_paths_with_evidence` học `BridgeEvidence` từ MỌI cầu của mọi độ trễ: `p_post` co về MỘT tâm và MỘT κ chung cho 30
độ trễ; nhánh "đang chạy" cộng `streak_shift`, co bằng DerSimonian–Laird với phương sai THEO CỤM KỲ QUAY, đo so với tỉ lệ
riêng THÔ của từng cầu bỏ ra chuỗi đang chạy. Đừng quay lại độ co đặt tay, đừng in `p_mean` như xác suất; trang in câu kết
luận TỪ `bridge_evidence_<mode>.json` (`tests/soi_cau/test_bridge_inference.py`). Số đo hiện tại: mọi cầu co về nền, kỹ năng
đã công bố không phân biệt được với 0 (`scripts/research/audit_forecast_ceiling.py`). Chi tiết: `documentation/architecture/claude-md-chi-tiet.md`, mục «Cầu theo đường».
Top cầu mỗi độ trễ (`path_prob._select_rule_indices`) chọn bằng `argsort(..., kind="stable")`, hoà điểm theo chỉ số: `argpartition`
và quicksort xếp phần tử hoà theo lệnh vector của CPU runner, nên 05-11-2026 hai lượt trên CÙNG dữ liệu giữ hai tập top lệch 13 cầu
và xác suất soi đường ổn định lệch 4,5·10⁻⁷. Mọi phép chọn top hay xếp hạng có thể hoà điểm phải dùng sắp xếp ổn định.

### Bảy kiểu cầu của trang tham chiếu thứ hai + phôi tuần

`src/soi_cau/bridge_rules.py` + `build_bridge_pages.py` in bảy trang `docs/soi-cau-*.html`
(LOTO, hai nháy, bạch thủ, Đặc Biệt, bộ số, Đặc Biệt theo thứ, LOTO theo thứ) và
`docs/tao-phoi-tuan.html`. Mọi kiểu dùng cặp vị trí a < b, số `10·d[a]+d[b]`; chỉ
luật "bước trúng" khác nhau — bị ghim từng ô bởi
`tests/soi_cau/test_bridge_rules.py` với `tests/fixtures/bridge_reference_2026-09-28.json`.
Hai điểm dễ sai: hai nháy BẤT ĐỐI XỨNG (số lộn về hai nháy KHÔNG tính); bộ số là
"số giữ nguyên trong một bộ qua các kỳ", không phải "ĐB rơi vào bộ". Trang
tần suất cũ `cau-giai-dac-biet.html` là thống kê khác, giữ nguyên (bảng gan theo bộ số cũ nay ở
`chu-ky-dac-biet.html`).

## XSMT/XSMN, sổ đăng ký mô hình, thước xếp hạng — 16-11-2026

Chi tiết và số đo: `documentation/qa/2026-11-16-nang-cap-lottery-intelligence-v3.md`.

- Lịch `regional-results.yml` (15-12-2026): 24 dòng cron mỗi giờ một mốc; job `due` bỏ lượt hẹn giờ khi cả hai miền đã
  có ngày đích `core.regional_domain.required_date` (trước 18:00 giờ VN là hôm qua). Một dòng 20:25 cũ chạy trưa hôm
  sau, kết quả miền về muộn 17,5–24 giờ (`documentation/qa/2026-12-15-lich-dong-bo-mien.md`).
- Bảng miền chỉ được nhận khi đầu bảng in ĐÚNG ngày được hỏi, đọc như một ngày trọn vẹn (`regional_lottery.shows_day`), và khi nó không
  trùng khít một kỳ trước đó của sổ (31-12-2026). Đừng quay lại phép tìm chuỗi con: `1/1` nằm trong `31/12`, nên trang còn hiện bảng
  31-12 sẽ thành kỳ 01-01, và ngày đã đủ ô không bao giờ được hỏi lại (`documentation/qa/2026-12-31-ngay-dau-nam.md`).
- Workflow miền chỉ ghi trang của mình (18-12-2026). Nó dựng hai trang miền rồi chốt gói bằng
  `site_assets.py --refresh docs --check`, như trang Vietlott. KHÔNG chạy `refresh_navigation.py`: lệnh ấy bọc lại mọi
  trang, và khối bằng chứng của từng trang đọc `xsmb.csv`. Lượt miền 18:39 rơi giữa commit chuẩn và commit phân tích của
  kỳ 18-12. Nó ghi lại 31 trang XSMB, nên lượt chốt kỳ xung đột khi đẩy và đỏ. Phép kiểm chạy thật bước dựng trên bản sao
  có sổ chuẩn đi trước trang (`documentation/qa/2026-12-18-mien-ghi-trang-xsmb.md`).
- Một ĐÀI miền Trung/Nam quay 18 giải: mức nền `core.regional_domain` (1 − 0,99¹⁸), không dùng hằng số XSMB. Bố cục giải
  khai MỘT lần ở đó; `ingest.regional_lottery` đọc cùng đối tượng. Mỗi đài là một bộ lồng cầu: kiểm riêng, không ghép kỳ
  của hai đài thành "hôm trước → hôm sau".
- `stats.regional_stats` dừng hẳn (`RegionalDataError`) khi sổ miền sai cấu trúc. p của phép theo lồng là đuôi χ²(45)
  trên năm lồng thấp; các phép khác là p mô phỏng. Hạt giống theo TÊN đài.
- `evaluation.regional_benchmark`: dự báo cho ngày d chỉ đọc kỳ có ngày < d (hai đài cùng ngày không thấy nhau).
  Đổi hằng số nào trong `CONFIG` thì tăng `BENCHMARK_VERSION`. Mô hình thêm SAU khi nhìn dữ liệu vào `POST_HOC_MODELS`.
  Lợi thế riêng từng đài hiệu chỉnh Holm trên MỌI cặp (đài, mô hình) vì `station_edges` chọn mô hình thắng ở mỗi đài.
  Khối kiểm định của trang miền chỉ in khi cả hai tệp số đo trùng ngày cuối của sổ miền (`load_evidence`).
  Trang miền in câu kết luận TỪ tệp số đo và KHÔNG công bố con số dự đoán cho đài: luật đang công bố là dự báo đều.
- `research.regional_cage_test`: đăng ký một lần mỗi đài, luật đối đóng băng, chỉ chấm kỳ sau ngày đăng ký, sổ chỉ nối
  thêm. Không sửa đăng ký; đổi luật thì tăng `VERSION`. Bến Tre và Bình Phước (hai đài đã đăng ký) được đối chiếu từng ô
  với một nơi ghi thứ hai ngày 18-11-2026: trùng 2 106/2 106 ô của 117 kỳ. Độ lệch lồng nằm trong kết quả công bố, không
  phải lỗi thu thập, nên đừng "sửa" sổ miền vì nó.
- `evaluation.model_registry`: trạng thái đọc từ CỔNG của chính mô hình (trust, quality_pass, promotion, gate), không suy
  từ giá trị xác suất; trọng số chỉ qua `weights_provenance`, trust cầu-kèo chỉ qua `trust_from_pack`. `history.csv` chỉ
  nối thêm. Thêm mắt xích mới vào chuỗi dự báo thì thêm mục vào sổ.
- `evaluation.forecast_metrics`: Top-K, hạng, AUC chia đều khối hoà (vector phẳng ra đúng mức ngẫu nhiên); khoảng tin
  cậy và hoán vị theo KỲ. Mốc của ECE là ECE của chính các xác suất ấy khi kết cục rút đúng theo chúng, không phải ECE
  của dự báo hằng số.

## Đài quay miền Bắc — 23-11-2026

Mọi đài miền Bắc dùng MỘT lần quay chung (Quyết định 2564/QĐ-BTC, từ 01-09-2005); «đài» là công ty phát hành
vé hôm ấy. Tên đài của một kỳ CHỈ qua `core.xsmb_schedule.venue_for` (lịch có thời kỳ `ERAS`); đừng chép bảng 7
đài ở chỗ khác. Lịch mới (công văn 15825/BTC-DCTC, dự kiến 2026, chưa chính thức) thì THÊM một thời kỳ đúng
ngày áp dụng, không sửa thời kỳ cũ. `stats.xsmb_venue_effects` (bước pipeline, `data/stats/venue/`, thẻ «Đài
quay» trên trang Phòng nghiên cứu): đồng nhất theo đài/thứ bằng hoán vị nhãn giữa các kỳ (1 999 lần: với 999
thì p Holm nhỏ nhất bằng α, không bao giờ kết luận được), lồng cầu từng đài và dãy «Toàn miền Bắc», e-detector
quên dần với ngưỡng theo tầm hoạch định (`DETECTOR_YEARS`; đừng đặt bằng ARL: bản đầu báo nhầm ở 3/6 đài), xác
suất theo đài chỉ đề bạt khi thắng CẢ hằng số LẪN tần suất gộp. Số đo hiện tại: không hiệu ứng đài hay thứ,
xác suất theo đài không chuẩn hơn; dãy gộp có một đợt lệch lồng đơn vị 20-04 → 24-11-2024, nằm trong kết quả công
bố: 306 kỳ 03–12/2024 trùng từng ô với Minh Ngọc và mketqua (`scripts/ops/crosscheck_canonical_history.py`, chạy
qua `diagnose-live-sources.yml` khi khai `crosscheck_start`). Kỳ 2015 → 08-2026 của sổ chuẩn đến từ MỘT nguồn mỗi
kỳ (bổ sung lịch sử, `min_agreement = 1`): một bất thường trên chúng phải đối chiếu như thế trước khi kết luận. `randomness_battery.weekday_effect` nhận thứ THẬT: chỉ số hàng chia 7 lệch nhãn sau mỗi ngày vắng.
Chi tiết: `documentation/research/2026-11-23-dai-quay-mien-bac.md`.

## Lịch nghỉ Tết và ngày của kỳ đã lưu — 20-12-2026

XSMB nghỉ bốn ngày mỗi Tết, từ ngày cuối năm âm lịch tới hết mùng 3 (`data/non_draw_days.json`). Trang của ngày nghỉ hiện
kỳ gần nhất ĐÃ quay, nên trong một chuỗi ngày nguồn trả bộ số trùng khít, ngày ĐẦU là kỳ thật. Đến 20-12-2026, năm kỳ cuối
trước Tết 2015–2019 nằm ở mùng 3 và lịch nghỉ các năm ấy lệch sớm một ngày. Ba điều gây ra lỗi: lần bổ sung lịch sử
16-09-2026 hỏi từ ngày mới về ngày cũ; bộ bóc gán ngày được hỏi cho kết quả (`sources._parse_result_from_prize_map`); và
`Lottery.fetch` một nguồn loại kỳ trùng khít mọi kỳ đã lưu, nên giữ ngày CUỐI của chuỗi. Từ 24-12-2026 bộ bóc đọc ngày in
trên trang nên lỗi ấy không lặp lại, trừ với nguồn không in ngày. `tests/ingest/test_shipped_history_calendar.py` buộc mọi Tết
trong sổ theo đúng luật ấy, dùng mùng 1 Tết ghim trong `tests/fixtures/tet_calendar.json` (tới 2035).

Kỳ kế tiếp, kỳ gần nhất và số kỳ còn thiếu CHỈ qua `core.time_policy` (`next_draw_day`, `latest_draw_day`, `missed_draws`,
`latest_complete_draw_date`; bản dùng chuỗi là `calendar_alignment.next_draw_date`), kể cả trong khối `run:` của workflow
(24-12-2026). Đừng viết `+ timedelta(days=1)` cho kỳ sau: đúng 361 ngày mỗi năm và sai ngay trước Tết.
`tests/repo/test_next_draw_has_one_source.py` đỏ khi có phép cộng trừ một ngày ngoài danh sách nêu tên ở đó.
`data/non_draw_days.json` khai TRƯỚC chín Tết 2027–2035 theo luật bốn ngày; đó là dự kiến, lịch chính thức chỉ công bố sát
Tết. Khác thì chỉ sửa danh sách ấy (Vietlott: `TET_NEW_YEAR`) rồi chạy tay `update-data.yml`: bộ học trực tuyến dời dự báo
đang mở theo lịch mới (`online_learning._overtaken`), `cleanup_artifacts` xoá tệp dự báo của ngày sau kỳ tới. Vào ngày đã
khai nghỉ, `live-results.yml` dò MỘT lượt lúc 18:45 và đỏ khi nguồn có đủ một kỳ mới.
`documentation/qa/2026-12-23-san-sang-tet-2027.md`.

Dời ngày một kỳ đã lưu thì đăng ký vào `data/date_corrections.json`. Mỗi lần dời cần ít nhất hai nơi ghi độc lập, đối
chiếu bằng `diagnose-live-sources.yml` với `crosscheck_start`. Lý do: dấu vân tay lịch sử của bộ học trực tuyến băm cả
ngày, và `online_learning.advance` chỉ nhận tiền tố khác sổ đúng bằng các lần dời đã đăng ký
(`test_every_shipped_learner_accepts_the_shipped_history`). Thiếu đăng ký thì lượt pipeline kế tiếp đỏ ở bộ học. Lô VIP
(`multi_hit_report.history_fingerprint`) cũng băm ngày. Dời ngày làm `benchmark.json` được đo lại trên CÙNG dải đóng
băng; đó là thiết kế, không phải dời `SECOND_ROUND_UNTIL`. Đừng dùng sổ đính chính để sửa ô. Chi tiết:
`documentation/qa/2026-12-20-ngay-tet-2015-2019.md`.

## Bộ máy Bayes theo đoạn của lồng cầu — 24-11-2026

`forecast.cage_bayes` (bước pipeline sau `xsmb_venue_effects`) dự báo chữ số lồng chục/đơn vị bằng BOCPD
Dirichlet–đa thức trên lưới `(κ, H)`, trộn fixed-share với CHÍNH dự báo đều. Cận tất định: log-loss chữ số
không kém dự báo đều quá `fixed_share_bound` (ln 2 + 0,0005 nat mỗi kỳ); đừng bỏ chuyên gia «đều» hay phần
chia sẻ: thiếu chia sẻ, sau một đoạn lệch trọng số của dự báo đều kẹt gần 0 hàng trăm kỳ. Thống kê theo độ dài đoạn
là tổng `r` kỳ gần nhất, CHUNG cho mọi chuyên gia (đoạn dài hơn `max_run` dùng `max_run` kỳ gần nhất); gộp đuôi theo
trọng số riêng từng chuyên gia thì mất tính chung ấy. Số đo: walk-forward LOTO +8,29 nat (z 1,19), gần hết từ đợt 2024
đã xác nhận và một đợt nhỏ 2022; tham số chọn SAU khi thấy đợt 2024 nên chỉ là mô tả. Mô hình CHẠY BÓNG
(`model_registry` luôn `shadow`, lý do không mang con số đổi mỗi kỳ); đủ điều kiện xét vào tổ hợp khi walk-forward
z ≥ 2,326 VÀ phép kiểm tiến cứu (`data/research/hypotheses/cage_bayes.*`, đăng ký trên dữ liệu tới 23-11-2026, e vượt
1/α = 100) qua — việc đưa vào vẫn là quyết định riêng. Đổi `CONFIG` thì tăng `VERSION`: đăng ký cũ vào `retired`, không
chấm lại kỳ cũ; sổ tiến cứu chỉ nối thêm. Chi tiết: `documentation/research/2026-11-24-bo-may-bayes-theo-doan.md`.

## Tự học hằng ngày — 22-12-2026

`forecast.self_study` (bước pipeline sau `special_methods`; trang `docs/tu-hoc.html` từ `pages.build_self_study`) mỗi tối đọc
lại toàn sổ, chấm 62 căn cứ chọn số (`IDEAS`), thử 1 265 giả thuyết ghép và đóng băng nhiều nhất một giả thuyết mỗi chế độ, đo
kết quả đẹp trên quá khứ còn giữ bao nhiêu ở năm sau, rồi trộn tất cả thành một dự báo CHẠY BÓNG. Nó không thay
`online_learning` (bầu chọn giữa các thành phần đang dùng) hay `knowledge_base` (luật số → số, vẫn chấm theo luật lúc đăng ký).
Thiết kế: `documentation/architecture/2026-12-22-tu-hoc-hang-ngay.md`; số đo: `documentation/qa/2026-12-22-tu-hoc-hang-ngay.md`.

- «Có bằng chứng» chỉ đến từ kỳ SAU `launched_on` (22-12-2026), bằng e-process trên tỉ số hợp lý CHÍNH XÁC của 27 (hoặc 1) lần
  rút đều. Mọi phép kiểm chia chung ngân sách α = 1% mỗi lần khởi động (`blend_threshold`, `idea_threshold`,
  `found_threshold`). z, khoảng 95% và trạng thái «còn dấu hiệu» đo trên quá khứ là mô tả; đừng để chúng thành bằng chứng.
- Đổi `CONFIG`, `GRID` hay danh sách `IDEAS` là đổi luật: tăng `VERSION`. `open_registry` cất sổ cũ vào `retired`, chấm lại từ
  đầu trên kỳ mới với NỬA ngân sách. Đừng sửa tay `data/research/hypotheses/self_study.{json,csv}`; giả thuyết đã ghi nhận
  không sửa, không xoá.
- Đừng bỏ chuyên gia «đều» hay phần chia sẻ của hỗn hợp: cận tất định `fixed_share_bound` dựa vào chúng.
- `xsmb/self_study` luôn `shadow` trong sổ đăng ký mô hình; `ready` (z đi tiến ≥ 2,326 và e vượt 600 trên kỳ mới) chỉ là điều
  kiện cần, việc đưa vào tổ hợp hay `prediction_board.SOURCES` là quyết định riêng.
- Mọi câu trên trang in từ `summary["reading"]`; đừng viết cứng kết luận. Thêm một căn cứ thì thêm cả cài đặt ngây thơ của nó
  trong `tests/forecast/test_self_study.py` (lớp `Plain`).

## Máy dò quy luật Đặc Biệt — 25-12-2026

`forecast.special_rules` (bước pipeline sau `self_study`; khối «Có quy luật nào không?» đầu phần Đặc Biệt của
`du-doan-ky-toi.html`) trộn Bayes chính xác 48,8 triệu cách lấy số từ các kỳ trước với giả thuyết kỳ quay công bằng. Một phép
tính cho cả bằng chứng lẫn dự báo: `E sau = E trước · 100 · p(số vừa về)`. Lý do cần nó: chuỗi đang chạy co mọi cầu về một mức
chung nên cho đáp án đúng 1,007% khi cài một cầu trúng 11% số kỳ. Số đo và lý do:
`documentation/research/2026-12-25-ra-soat-dac-biet.md`.

- Kỳ quay công bằng thì E có lúc ≥ 100 với xác suất không quá 1%, dù thử bao nhiêu quy luật. Đừng thay bằng «chọn cầu trúng
  nhiều nhất», đừng in tỉ lệ trúng trong mẫu như xác suất.
- Đăng ký là hai hằng số `VERSION` và `LAUNCHED_ON`. Đổi quy luật, mức trúng, sức nặng hay `CONFIG` là đổi luật: tăng `VERSION`,
  dời `LAUNCHED_ON` tới ngày chưa quay, ghim lại dấu vân tay trong phép kiểm. Mỗi bản có NỬA ngân sách sai của bản trước.
- «Có quy luật» chỉ đến từ kỳ SAU `LAUNCHED_ON` và khi nhật ký khớp phép tính lại; bằng chứng trên kỳ cũ chỉ là «dấu hiệu».
  `data/research/hypotheses/special_rules.csv` chỉ nối thêm.
- `xsmb/special_rules` luôn `shadow`. Đưa vào tổ hợp hay `prediction_board.SOURCES` là quyết định riêng.
- Sửa phép đếm thì chạy `scripts/research/benchmark_special_rules.py` (tám quy luật cài sẵn phải được tìm ra, bốn sổ công bằng
  phải im lặng). Phép kiểm chính là đẳng thức ở trên, quanh ranh giới đoạn.

## Kỷ luật kiểm thử

Phép kiểm phải ĐỎ khi hành vi nó đặt tên bị đảo. Mỗi phép kiểm mới phải được
thử bằng đột biến — đổi đúng thứ nó canh và xác nhận nó đỏ. Một phép kiểm
quét qua tập rỗng là phép kiểm không thể đỏ: khi tập có thể rỗng, ghim chính
LUẬT trên dữ liệu dựng sẵn.

Chạy bộ kiểm: `PYTHONPATH=src OMP_NUM_THREADS=1 python3 -m pytest -q -n auto --dist loadfile` — đúng lệnh của `release_check.sh`
(31-12-2026), bốn phút trên bốn lõi thay vì mười bốn. Vì thế phép kiểm không được ghi vào cây kho hay dùng tên tệp tạm cố định,
và danh sách tham số không được phụ thuộc thứ tự của `set`: các tiến trình phải gom ra cùng một danh sách.

Phép kiểm bị bỏ qua cũng là phép kiểm không thể đỏ (16-12-2026). Job `test` của `ci.yml` cài Chromium và chạy với
`UI_BROWSER_REQUIRED=1`, `TESTS_FORBID_SKIPS=1`: ở đó mọi phép bỏ qua (trong hàm, cả tệp, tham số rỗng) là ĐỎ
(`tests/conftest.py`). Playwright và PyMuPDF CHỈ đi qua `tests/browser_helpers.py`. Dữ liệu một phép kiểm cần thì ghim trong
`tests/fixtures`, đừng đọc lịch sử git: CI clone nông. Đến ngày ấy 26 phép kiểm bỏ qua ở mọi lượt CI, một đã mục
(`documentation/qa/2026-12-16-phep-kiem-bi-bo-qua.md`).

Khối `run:` của workflow là MÃ, không phải văn bản:
`tests/repo/test_workflow_shell_behaviour.py` chạy nguyên khối lấy từ YAML bằng
đúng lệnh shell của GitHub, chỉ thay đồng hồ, lệnh ngủ, nguồn và lệnh đẩy.
Soi chuỗi trong YAML không thấy được lỗi hệ bát phân của `$(date +%H)` hay
một vòng thử lại tự kẹt giữa rebase — cả hai đã xảy ra thật. Khối lệnh soi nội dung tệp sinh ra thì chạy trên đầu ra của trình
dựng thật, không trên bản giả chép tay các chuỗi nó đòi (25-12-2026: một workflow đỏ ngay sau khi gộp vì thế). Khối `run:` không chứa
`${{ }}` nào (25-11-2026): đầu vào dispatch, đầu ra bước khác, tên sự kiện đi qua `env:` rồi
đọc là `"$BIEN"`, vì runner thay biểu thức vào văn bản lệnh trước khi shell đọc
(`test_no_workflow_substitutes_an_expression_into_a_run_block`).

Số kiểm thử và bằng chứng phát hành gần nhất nằm trong PR và `documentation/qa/`.
Bốn kịch bản chốt phát hành
(`release_check.sh`, `domain_challenger_check.sh`, `number_integrity_check.sh`,
`research_release_check.sh`) cũng xanh. Đỏ một phép kiểm nghĩa là thay đổi của
bạn làm đỏ nó — không có sẵn phép kiểm đỏ nào để đổ lỗi.

## Nguồn & bằng chứng suy luận của con số — 03-10-2026

Theo yêu cầu ngày 10-10-2026, mọi trang KHÔNG hiện tooltip khi rê chuột hoặc
nhận tiêu điểm từ chuột; bỏ cả tooltip mặc định từ `title` HTML/SVG, giữ nội
dung mô tả cho trình đọc màn hình. Các ô Vietlott không gạch chân khi hover.
Mọi con số trong `#app-main` vẫn có gợi ý khi điều hướng BẰNG BÀN PHÍM (nguồn
tóm tắt, số bước, gợi ý thao tác) và ngăn kéo `<dialog>` (nhấp: ngữ cảnh, nguồn, các bước,
độ tin cậy nếu có). `src/web/assets/app-evidence.js` dùng ủy quyền sự kiện ở cấp
tài liệu nên phủ cả bảng do JS dựng sau khi tải; nhận diện "con số" bằng chữ
của phần tử (≤ 24 ký tự, khớp `NUM`), không gắn lớp sẵn cho từng ô.

- Danh mục: `src/web/evidence_catalog.py` → khối `#app-evidence-data` trong
  `<head>`, chèn bởi `page_output._attach_evidence` (bóc rồi chèn, lũy đẳng).
  KHÔNG đặt thẻ ở đuôi khung: `_DUOI_KHUNG` neo vào đó. Trang mới phải có mục
  trong `_catalog` (`test_the_catalog_covers_every_page_a_reader_can_reach`).
- "Nguồn" là bộ dữ liệu và phép tính mô tả bằng lời; luật riêng tư của kho áp
  lên MỌI chuỗi danh mục. Liên kết nguồn chỉ trỏ tới trang nội bộ đã xuất bản.
- Số đã có chức năng nhấp (`[data-key]`, `.tr-number`, nút, liên kết,
  `[onclick]`, `[tabindex]`) GIỮ chức năng ấy; bằng chứng mở bằng Alt + nhấp
  (pha bắt, chặn trình xử lý của trang) hoặc nhấn giữ trên màn hình cảm ứng.
- Bằng chứng riêng cho giá trị: `data-evidence="<id>"` trên phần tử hoặc
  `data-evidence-row="<id>"` trên hàng bảng, mục nằm trong khối JSON
  `[data-app-evidence-values]` (`evidence_catalog.values_block`) hoặc
  `window.appEvidence.register`. Ví dụ: hàng thành phần ML trên `dashboard.html` in phép co
  `p = trust·thô + (1 − trust)·nền` bằng số thật, `confidenceScore` = model_trust.
- Bàn phím: mỗi bảng hoặc khối có số (`section`, `article`, `.ui-card`…) là
  MỘT điểm dừng Tab (`data-evidence-region`, gắn khi quét và khi DOM đổi);
  mũi tên chọn số (lên/xuống theo cột trong bảng), Enter/Space mở bằng chứng,
  `aria-live` đọc giá trị. ĐỪNG gắn tabindex cho từng con số: trang thống kê có
  hàng nghìn con số. tabindex do module tự gắn không làm số thành "đã có chức
  năng nhấp".
- Câu nhắc dự báo (`_GHI_CHU_DU_BAO`) phải đúng với số đo của kho; đừng viết
  cứng kết luận mà trang khác in TỪ SỐ ĐO (ví dụ "cầu dài có đáng tin hơn?").

## Hợp đồng giao diện bổ sung — 26-09-2026

- `app-theme.js` chạy đồng bộ trong head sau CSP, trước CSS. `.dark` biểu thị
  màu đã phân giải; không có `data-ui-theme` là theo OS. Nút theme đảo màu
  thực tế ngay lần bấm đầu, lưu `app-theme`, đồng bộ các tab và chịu lỗi storage.
- Global Search: `#app-global-search` / `#app-global-search-input`, Ctrl/Cmd+K;
  đích lấy SITE_NAV + LANDING_SECTIONS, dedup href. Dialog đặt trước app-main
  để quy tắc bóc/bọc shell vẫn lũy đẳng.
- Sidebar Filter: `#app-sidebar-filter`, chỉ lọc nhóm đang hiển thị. Không
  dùng lại input, query hoặc handler global search.
- Theo yêu cầu mới ngày 26/09/2026, rail/header dùng SVG gốc Nexlink tại
  `src/web/assets/nexlink`, giữ đúng đường nét, opacity và header. Từ 05-10-2026,
  rail theo thứ tự nhóm trong `SITE_NAV`: Kết quả → Vietlott → Thống kê → Soi cầu → Dự báo →
  Nghiên cứu & công cụ. Từ 13-12-2026 «Thống kê LOTO» và «Thống kê Đặc Biệt» gộp thành một nhóm «Thống kê» với ba cụm
  Tổng quan → Đặc Biệt → LOTO. Sáu nút nhóm
  có nhãn ngắn; tìm kiếm và đóng menu là hai nút riêng ngoài tablist. Không
  thêm lại hai lối tắt lặp với menu con. Mũi tên, Home/End chọn nhóm; chỉ nhóm
  đang chọn có `tabindex=0`.
  Sidebar dùng outline Flaticon Rounded chuyển nguyên hình học sang SVG.
  `nexlink_icons.py` là renderer của shell; không thay bằng Lucide tương tự.
  Lucide tại `src/web/assets/icons` chỉ còn dùng trong nội dung/global search.
  Mọi bộ icon có provenance; không vẽ lại hoặc dùng Unicode/icon font.
- Mọi bề mặt/chữ/viền/control/modal phải đọc token; màu có nghĩa dữ liệu dùng
  cặp token riêng, kiểm AA cả hai theme. Không dùng OS media riêng để bỏ qua
  lựa chọn sáng tường minh. Bản in đặt lại token sáng để chữ đọc được.
- Sửa ui_theme thì dựng ui.css, chạy `scripts/web/extract_critical_css.py`, rồi
  dựng HTML bằng process mới để không giữ module critical đã import.
- `tests/frontend` chạy bằng `npm ci --prefix tests/frontend` và
  `npm test --prefix tests/frontend`; fixture shell lấy từ generator nguồn.

Đặc tả: `documentation/architecture/2026-09-26-theme-search-icons-design.md`.
