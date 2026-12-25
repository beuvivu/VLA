# Nâng scikit-learn 1.10.0, tzdata 2026.6, PyYAML 6.0.5, pydantic-settings 2.16.4 — 22-12-2026

## Vì sao không gộp thẳng bốn PR Dependabot

| PR | Gói | Sửa | Trạng thái CI |
| --- | --- | --- | --- |
| #266 | PyYAML 6.0.3 → 6.0.5 | `requirements-dev.txt`, `vietlott/requirements-dev.txt` | đỏ |
| #267 | pydantic-settings `>=2.16.0` → `>=2.16.4` | `vietlott/requirements.txt` | đỏ |
| #268 | scikit-learn 1.9.1 → 1.10.0 | `requirements.txt`, `vietlott/requirements.txt` | đỏ |
| #269 | tzdata 2026.4 → 2026.6 | `requirements.txt`, `requirements-live.txt` | xanh |

Ba PR đỏ ở `vietlott/tests/test_packaging.py::test_requirements_files_say_the_same_as_pyproject`: Dependabot sửa
`vietlott/requirements*.txt` mà không sửa `vietlott/pyproject.toml`. Cả bốn chưa có phép so đầu ra pipeline cũ/mới.
PR này sửa đồng bộ mọi chỗ ghim, kể cả `pyproject.toml`.

| Gói | Cũ | Mới | Phát hành | Chỗ sửa |
| --- | --- | --- | --- | --- |
| scikit-learn | 1.9.1 | 1.10.0 | 09-12-2026 | `requirements.txt` |
| tzdata | 2026.4 | 2026.6 | 28-10-2026 | `requirements.txt`, `requirements-live.txt` |
| PyYAML (dev) | 6.0.3 | 6.0.5 | 15-12-2026 | `requirements-dev.txt`, lệnh pip trong `overdue-alarm.yml` |
| pyyaml (engine, dev) | `>=6` | `>=6.0.5` | | `vietlott/requirements-dev.txt`, `vietlott/pyproject.toml` |
| pydantic-settings (engine) | `>=2.16.0` | `>=2.16.4` | 03-12-2026 | `vietlott/requirements.txt`, `vietlott/pyproject.toml` |

Cận `scikit-learn>=1.4` của engine giữ nguyên, khác PR #268. scikit-learn 1.10 cần Python ≥ 3.12, còn sàn
`requires-python` của engine là 3.11 và `vlm-ci.yml` kiểm cả 3.11. Lượt CI đầu của PR này đặt cận `>=1.10.0` và job
Python 3.11 không cài được engine. Engine chạy trên 3.15 vẫn cài 1.10 qua khoảng `>=`.

## `LogisticRegression(C=…)` → `alpha=1/C`

scikit-learn 1.10 đánh dấu `C` sắp gỡ (gỡ ở 1.14) và báo `FutureWarning` mỗi lần `fit`. Ghi chú của bản phát hành:
`alpha = 1/C` cho đúng cùng kết quả. Lượt chạy production trên bản mới in cảnh báo ấy 95 lần, tất cả trong
`multi_hit_report` (Lô VIP). Mọi chỗ khởi tạo trong VLA đều đã đổi:

| Tệp | Cũ | Mới |
| --- | --- | --- |
| `src/forecast/multi_hit_forecast.py` | `C=c` (lưới `C_GRID`), `C=1.0` | `alpha=1 / c`, `alpha=1.0` |
| `src/forecast/multi_hit_vip.py` | `C=cfg.calibration_c` | `alpha=1 / cfg.calibration_c` |
| `src/forecast/multi_hit_benchmark.py` | `C=0.01` | `alpha=100.0` |
| `src/forecast/modeling/stacking.py` | `C=0.5` | `alpha=2.0` |
| `src/evaluation/regional_benchmark.py` | `C=1.0` | `alpha=1.0` |
| `src/research/vla/models.py`, `scripts/research/demo_probability_losses.py` | `C=1e6` | `alpha=1e-6` |
| `tests/core/test_model_pack_equivalence.py` | `C=c` | `alpha=alpha` |

Tên `C` của các cấu hình riêng (`C_GRID`, `Model.C`, `calibration_c`, khoá `"C"` trong `vip.json`) giữ nguyên: chúng là
hợp đồng dữ liệu của kho, không phải tham số của scikit-learn. Sau khi đổi, lượt chạy thô không còn `FutureWarning` nào.

`vietlott_engine.ml_models.gcn` giữ `C=0.1`: engine còn chạy trên Python 3.11, nơi chỉ có scikit-learn ≤ 1.9, và `alpha`
chưa có ở đó. Trên 1.10 nó báo `FutureWarning` nhưng vẫn chạy đúng. Muốn bỏ `C` ở engine thì phải nâng sàn `requires-python`
lên 3.12 trước scikit-learn 1.14; đó là quyết định riêng.

## Phép so đầu ra pipeline cũ/mới

Hai bản kho tách rời (`git worktree`) của `main` cf4eb98. Hai môi trường Python 3.15 (3.15.0b4) chỉ khác đúng ba gói
(so bằng `uv pip freeze`): scikit-learn 1.9.1 → 1.10.0, tzdata 2026.4 → 2026.6 và PyYAML 6.0.3 → 6.0.5. PyYAML chỉ dùng
trong bộ kiểm. pydantic-settings chỉ engine Vietlott dùng, pipeline XSMB không nạp nó.

Chạy `src/pipeline.py --skip-sync` với mọi tham số và biến môi trường như `update-data.yml`, hai lượt song song trên cùng
máy. Không có mạng thì sổ xlsx (không vào git) được dựng lại bằng `Lottery.load()` + `dump()`, như lần nâng 15-12.

Có hai cặp lượt chạy:

- **Như production, cùng mã `main`, chỉ đổi thư viện.**
  - Cả hai lượt thoát 0, mỗi lượt khoảng 560 giây.
  - 1 419 tệp trong `data/`, `docs/`, `models/`, `images/`: 1 415 trùng từng byte, 4 xlsx trùng nội dung (chỉ khác giờ lưu).
- **Thô, mã của PR này trên thư viện mới, so với mã `main` trên thư viện cũ.** Thay `pipeline._keep_committed_when_unchanged`
  bằng hàm rỗng ở cả hai bản, nên bước trả tệp về HEAD không che khác biệt nào.

| So sánh (lượt thô) | Kết quả |
| --- | --- |
| Tệp đầu ra | 1 419 / 1 419, không thiếu, không thừa |
| Trùng từng byte | 1 381, gồm mọi tệp CSV và mọi gói `models/*.joblib` |
| Chỉ khác khoá dấu giờ ghi (`generated_at`, `learned_at_utc`, `trained_at_utc`…) | 30 JSON |
| Khác vì mang lại dấu giờ ấy | 4: `model_registry/registry.json` (mã băm của `calibration_*`, `weights_*`, `kb.json`), `docs/dashboard.html` (in `learned_at_utc`), `docs/index.html` (giờ sinh trang), `docs/assets/release.json` (mã băm hai trang) |
| xlsx trùng nội dung | 4 |
| Lệch số, kể cả nhiễu dấu phẩy động | 0 |
| Xác suất công bố (94 tệp `predict_next_*`, cả kỳ 23-12 vừa tính) | trùng từng byte |

Với `alpha = 1/C`, Lô VIP (`multi_hit_forecast`, `multi_hit_vip`, `multi_hit_benchmark`) cho `vip.json` trùng từng số.
Tệp ấy chỉ khác ở `generated_at`.

## Gói mô hình ghi bằng 1.9.1

Lượt trên bản mới in `InconsistentVersionWarning` 68 lần: mỗi lần nạp một gói `models/*.joblib` (HistGradientBoosting,
LogisticRegression, LabelEncoder), cảnh báo ghi rằng gói được lưu bằng 1.9.1. Phép so trên cho thấy các gói ấy dự báo
trùng từng byte dưới 1.10.0.

`model_io.dump_pack_unless_equivalent` giữ tệp cũ khi gói mới tương đương, nên tệp lưu bằng 1.9.1 còn nguyên tới khi mô
hình học ra tham số khác. Cảnh báo ấy sẽ còn trong log tới lúc đó. Đây là hành vi cố ý (chạy lại trên cùng dữ liệu phải ra
cùng tệp), nên PR này không ép ghi lại gói.

## Kiểm thử

- Engine Vietlott, bản mới (scikit-learn 1.10.0, pydantic-settings 2.16.4, PyYAML 6.0.5): 1 024 qua, 3 bỏ qua. Sau khi trả `gcn.py` về
  `C=0.1`, bốn tệp kiểm chạm `gcn` (`test_ml`, `test_api_security`, `test_forecast_causality_inference`, `test_packaging`): 114 qua.
- VLA, bản mới, chạy với `-W error::FutureWarning:sklearn` để mọi cảnh báo sắp gỡ của scikit-learn thành lỗi: xem mô tả PR.
- Phép kiểm khớp ghim (`tests/repo/test_python_version.py`, `vietlott/tests/test_packaging.py`): xanh.
