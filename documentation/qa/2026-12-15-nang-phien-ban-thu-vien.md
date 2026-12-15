# Nâng phiên bản thư viện thay năm PR Dependabot — 15-12-2026

## Vì sao không gộp thẳng năm PR Dependabot

Dependabot mở năm PR ngày 08-11-2026 (#215–#219). Cả năm đỏ CI vì mỗi PR chỉ sửa MỘT chỗ ghim, trong khi kho buộc mọi
chỗ ghim cùng một gói phải khớp:

| PR | Sửa | Phép kiểm đỏ |
| --- | --- | --- |
| #219 pandas 3.1.1 | `requirements.txt` | `tests/repo/test_python_version.py`: hai lệnh pip viết thẳng trong workflow vẫn ghim 3.1.0 |
| #216 pydantic 2.14.3 | `requirements.txt`, `requirements-live.txt`, `vietlott/requirements.txt` | `vietlott/tests/test_packaging.py`: `pyproject.toml` của engine không đổi |
| #215 duckdb ≥ 2.0.0, #217 mypy ≥ 2.4.1, #218 sqlalchemy ≥ 2.1.8 | `vietlott/requirements*.txt` | như trên |

## Bản chọn

Bản ổn định mới nhất của mỗi gói, đã phát hành ít nhất 11 ngày, có wheel cho Python 3.15:

| Gói | Cũ | Mới | Phát hành | Chỗ sửa |
| --- | --- | --- | --- | --- |
| pandas | 3.1.0 | 3.1.2 | 30-11-2026 | `requirements.txt`; lệnh pip trong `dashboard-refresh.yml`, `update-data.yml` |
| pydantic (kéo theo pydantic-core 2.50.5) | 2.14.2 | 2.14.4 | 19-11-2026 | `requirements.txt`, `requirements-live.txt` |
| pydantic (engine) | `>=2.7,<3` | `>=2.14.4,<3` | | `vietlott/requirements.txt`, `vietlott/pyproject.toml` |
| sqlalchemy (engine) | `>=2.0,<3` | `>=2.1.10,<3` | 04-12-2026 | như trên |
| duckdb (engine) | `>=1.5.6` | `>=2.0.1` | 20-11-2026 | như trên |
| mypy (engine, dev) | `>=2.4.0` | `>=2.4.1` | 28-10-2026 | `vietlott/requirements-dev.txt`, `vietlott/pyproject.toml` |

Engine ghim theo khoảng `>=`, nên CI vốn đã cài bản mới nhất: máy phiên làm việc và runner đang chạy duckdb 2.0.0,
sqlalchemy 2.1.8 và pydantic 2.14.3. Cận dưới mới ghi lại bản đang chạy thật, theo luật «cận dưới theo bản CI đang cài» của
`vietlott/CHANGELOG.md`. Với duckdb, cận ấy còn có thêm tác dụng: một bản 1.x không mở được tệp `vietlott.duckdb` mà bản
2.0 đã ghi, và workflow lưu tệp ấy trong cache.

## Phép so đầu ra pipeline cũ/mới

Hai bản kho tách rời (`git worktree`) của `main` 2154c99a6. Hai môi trường Python 3.15 chỉ khác đúng ba gói:
pandas 3.1.0 → 3.1.2, pydantic 2.14.2 → 2.14.4, pydantic-core 2.50.2 → 2.50.5 (so bằng `uv pip freeze`).

Chạy `src/pipeline.py --skip-sync` với mọi tham số và biến môi trường như `update-data.yml`, hai lượt song song trên
cùng máy. Không có mạng thì sổ xlsx (không vào git) được dựng lại bằng `Lottery.load()` + `dump()`. Bước ấy ghi lại cả
`data/xsmb*.csv`/`.json`, và mọi tệp ấy trùng từng byte bản git dưới cả hai bản pandas.

Có hai cặp lượt chạy:

- **Như production.** Sau mỗi bước, pipeline trả tệp chỉ khác bản HEAD ở dấu giờ hoặc nhiễu số thực về đúng bản HEAD.
  Kết quả:
  - Cả hai lượt thoát 0, mỗi lượt khoảng 393 giây.
  - 1 413 tệp trong `data/`, `docs/`, `models/`, `images/`: 1 408 trùng từng byte, 5 xlsx trùng nội dung (chỉ khác giờ lưu).
  - Hai lượt trả về HEAD đúng cùng danh sách tệp.
  - So với bản production đã commit, cả hai lượt chỉ khác ở ba ảnh JPEG của README.
- **Thô.** Thay `pipeline._keep_committed_when_unchanged` bằng hàm rỗng, nên phép so không bị bước trả về che nhiễu.

| So sánh (lượt thô) | Kết quả |
| --- | --- |
| Tệp đầu ra | 1 413 / 1 413, không thiếu, không thừa |
| Trùng từng byte | 1 387 |
| Chỉ khác khoá dấu giờ ghi (`core.atomic_io.WRITE_STAMP_KEYS`) | 18; hai lượt ghi cách nhau 1 giây |
| xlsx trùng nội dung | 5 |
| Khác vì mang lại dấu giờ ấy | 3: `model_registry/registry.json` (mã băm của `calibration_loto.json`, `weights_loto.json`, `kb.json`), `docs/dashboard.html` (in `learned_at_utc`), `docs/assets/release.json` (mã băm của dashboard) |
| Lệch nhiễu số thực | 0 |
| Xác suất công bố (`prob` của 376 tệp `predict_next_*`, cả kỳ 16-12 vừa tính lại) | trùng từng chữ giữa hai lượt và với bản production |
| Cảnh báo trong log pipeline | 0 ở cả hai lượt |

## Kiểm thử

- Engine, bản mới (pydantic 2.14.4, sqlalchemy 2.1.10, duckdb 2.0.1, mypy 2.4.1): 1 015 qua, 4 bỏ qua. Bằng đúng số của
  bản đang chạy trước khi nâng.
- VLA, bản mới, chạy với `-W error::pandas.errors.Pandas4Warning` để mọi cảnh báo sắp gỡ của pandas thành lỗi: 4 553
  qua, 26 bỏ qua, không cảnh báo nào.
- Phép kiểm khớp ghim (`tests/repo/test_python_version.py`, `tests/repo/test_workflows.py`,
  `vietlott/tests/test_packaging.py`): xanh.
