# Mỗi phiên bản thư viện khai ở một nơi — 01-01-2027

## Vì sao

Từ 08-11-2026 Dependabot mở 13 PR nâng thư viện. 11 PR đỏ, không PR nào gộp được, và hai lần phải làm lại thành một PR bằng tay
([15-12](2026-12-15-nang-phien-ban-thu-vien.md), [22-12](2026-12-22-nang-scikit-learn-1-10.md)). Không thư viện nào hỏng: cùng một
phiên bản khai ở nhiều tệp, còn Dependabot chỉ sửa một.

| Nơi khai thứ hai | PR đỏ vì nó |
|---|---|
| `vietlott/requirements*.txt`, bản chép của `vietlott/pyproject.toml` | #215, #216, #217, #218, #266, #267, #268, #294, #295, #297 |
| Số phiên bản viết thẳng trong lệnh `pip install` của workflow | #219, #297 |

Sáu PR (#215, #217, #218, #267, #294, #295) chỉ nâng cận dưới `>=` của engine nên không đổi bản nào CI cài. Nhật ký Dependabot
ngày 27-12 cho thấy vì sao: mục `/` đọc cả tệp `.txt` trong thư mục con và nâng cận dưới ở `vietlott/requirements*.txt`; mục
`/vietlott` đọc `pyproject.toml` và chỉ mở PR khi bản mới ra ngoài khoảng cho phép.

## Đã đổi

1. **Engine** chỉ khai ở `vietlott/pyproject.toml`. Hai tệp `vietlott/requirements*.txt` đã gỡ: không workflow, `Dockerfile` hay
   `Makefile` nào dùng.
2. **Bốn lệnh cài** trong `ci.yml`, `inspect-reference.yml`, `overdue-alarm.yml` và `update-data.yml` chỉ nêu tên gói; phiên bản lấy
   từ tệp `requirements` qua `-c`.
3. **`requirements-tools.txt`** (pytest, pytest-xdist, PyYAML, ruff) tách khỏi `requirements-dev.txt`, vì `-c` chỉ dùng được với tệp
   phẳng: với `-c requirements-dev.txt`, pip 26.1 cài luôn mọi gói của các tệp lồng. `pip install -r requirements-dev.txt` vẫn cài
   đúng 22 gói như trước.
4. **`dependabot.yml`** gom mọi bản nâng nhỏ (minor, patch) của một tuần vào một PR. Bản lớn mở riêng, để một bản không tương thích
   không chặn các bản khác. Các action của GitHub cũng vào một PR.

Không thư viện nào đổi phiên bản trong đợt này.

## Phép kiểm

- `tests/repo/test_python_version.py::test_every_version_is_declared_in_one_place_only` đọc mọi lệnh cài trong workflow. Gói đã có trong
  `requirements*.txt` mà còn ghim tay, thiếu `-c`, hoặc `-c` trỏ tệp lồng thì đỏ; gói ngoài các tệp ấy phải ghim `==`, mọi nơi cùng bản.
- `tests/repo/test_python_version.py::test_dependabot_opens_one_pull_request_for_all_small_upgrades` canh `dependabot.yml`.
- `vietlott/tests/test_packaging.py::test_dependencies_are_declared_only_in_pyproject` đỏ khi engine có lại tệp chép.
- `tests/install_helpers.py` là bộ đọc lệnh cài dùng chung, trên `scripts/ops/audit_install_set.py`; trước đó ba phép kiểm tự dò chuỗi `==`.

## Kiểm chứng

- Bốn lệnh cài mới chạy thử trong môi trường sạch ra đúng các phiên bản cũ.
- Giả lập PR của Dependabot, tức chỉ sửa `requirements*.txt`: nâng riêng từng gói thì 21/22 gói xanh; nâng 21 gói ấy cùng lúc, cả 683
  phép kiểm của `tests/repo` xanh. `lightgbm` đỏ đúng chủ ý: `.github/accepted-vulnerabilities.json` ghi theo số bản, nên đổi bản thì
  phải xem lại mục ấy.
- 16 chỗ hỏng có chủ ý đều đỏ.
- Danh sách gói mà `weekly-checks.yml` dò lỗ hổng không đổi.
- Tệp cấu hình Dependabot hợp lệ theo lược đồ của `check-jsonschema` (`vendor.dependabot`).

## Giữ nguyên

- Nâng thư viện tính toán (numpy, scipy, pandas, scikit-learn, lightgbm) vẫn cần so đầu ra pipeline cũ và mới trước khi gộp, như hai lần
  trước. CI xanh chưa đủ để nói xác suất công bố không đổi.
- `playwright`, `pymupdf`, `pip-audit` ghim trong workflow và nâng bằng tay.
