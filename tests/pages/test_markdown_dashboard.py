from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_markdown_dashboard_builder_runs_on_repository_data(tmp_path: Path) -> None:
    dashboard = tmp_path / "DASHBOARD.md"
    subprocess.run(
        [
            sys.executable,
            "src/pages/build_markdown_dashboard_v3.py",
            "--output",
            str(dashboard),
        ],
        check=True,
    )

    assert dashboard.is_file()
    text = dashboard.read_text(encoding="utf-8")

    required = [
        "# ✨ VLA · TRUNG TÂM PHÂN TÍCH XSMB",
        "Giao diện cân đối · chú giải rõ ràng",
        "## 🎟️ Kết quả ngày và kỳ tiếp theo",
        "## 🔮 Khu vực xác suất",
        "## 🔥 Ma trận nhiệt tần suất 00–99",
        "## ⏳ Gan và nhịp",
        "## 🤖 AI/ML và động lực",
        "## 🧬 Markov · chuyển tiếp · phụ thuộc",
        "## 🧩 Cấu trúc và cặp số",
        "## 📆 Bảng Đặc Biệt và quan hệ có điều kiện",
        "## 🧪 Mức ý nghĩa và nghiên cứu",
        "Màu | Khoảng giá trị | Ý nghĩa",
        "Đối tượng | Giá trị | So sánh / căn cứ | Ý nghĩa | Thanh so sánh",
        "Điểm động lực",
        "Sau co về nền",
        "lịch 7 cột",
        "Đồng xuất hiện Phi",
        "Phòng chiến lược",
        "q (FDR)",
        "Kiểm toán và liên kết chi tiết",
    ]
    for marker in required:
        assert marker in text, marker

    assert text.count("Đầu\\Đuôi") >= 12
    assert text.count("Màu | Khoảng giá trị | Ý nghĩa") >= 12
    assert text.count("| Ý nghĩa | Thanh so sánh |") >= 20
    assert text.count("▰") >= 20
    assert text.count("🟪") >= 10

    assert "| month_key | 01 | 02 | 03 | 04 | 05 |" not in text
    assert "_Chưa có dữ liệu._" not in text
    for claim in ("Xác suất động lực", "Độ nâng chuyển tiếp", "duy trì dương", "Tín hiệu tăng so với nền"):
        assert claim not in text, claim

    assert "Complete Data Catalog" not in text
    assert len(text) > 70_000


def test_redirected_build_reports_the_path_it_actually_wrote(tmp_path: Path) -> None:
    output = tmp_path / "board.md"
    result = subprocess.run(
        [sys.executable, "src/pages/build_markdown_dashboard_v3.py", "--output", str(output)],
        check=True,
        capture_output=True,
        text=True,
    )
    assert str(output) in result.stdout, result.stdout
    assert "DASHBOARD.md" not in result.stdout, (
        "báo cáo đường dẫn mặc định trong khi ghi ra chỗ khác"
    )


def test_the_conditional_table_puts_the_raw_rate_beside_its_baseline_in_evidence_order(tmp_path: Path) -> None:
    import pandas as pd

    from pages.build_markdown_dashboard_v3 import _conditional

    path = tmp_path / "conditional.csv"
    pd.DataFrame(
        [
            {"prev_special_2d": "37", "next_loto": "52", "count": 3, "base_count": 4, "conditional_rate": 0.75,
             "baseline_rate": 0.24, "posterior_rate": 0.2401, "lift": 1.0004, "p_value": 0.04, "q_value_fdr": 1.0},
            {"prev_special_2d": "42", "next_loto": "96", "count": 30, "base_count": 60, "conditional_rate": 0.5,
             "baseline_rate": 0.24, "posterior_rate": 0.2450, "lift": 1.0208, "p_value": 1e-5, "q_value_fdr": 0.03},
        ]
    ).to_csv(path, index=False)
    text = _conditional(path)
    rows = [line for line in text.splitlines() if line.startswith("| 1 ") or line.startswith("| 2 ")]
    assert "`42` → **`96`**" in rows[0] and "Qua FDR 5%" in rows[0] and "30/60" in rows[0]
    assert "`37` → **`52`**" in rows[1] and "Chưa có bằng chứng lệch khỏi mức nền" in rows[1]
    assert "| Mức nền |" in text and "24.00%" in rows[1]
    assert text.startswith("> Xếp theo p tăng dần") and "1 ô lệch khỏi mức nền" in text


def _rows(text: str) -> list[list[str]]:
    return [[cell.strip() for cell in line.strip("|").split("|")] for line in text.splitlines()
            if line.startswith("| ") and line[2:3].isdigit()]


def test_the_lag_table_names_the_right_state_and_prints_its_evidence(tmp_path: Path) -> None:
    import pandas as pd

    from pages.build_markdown_dashboard_v3 import _lag_dependency

    path = tmp_path / "lag.csv"
    shared = {"baseline_rate": 0.01, "posterior_rate": 0.01, "lift": 1.0, "q_value_fdr": 0.91}
    pd.DataFrame([
        {"number": "08", "lag": 28, "state": 0, "count": 40, "base_count": 4200, "conditional_rate": 40 / 4200,
         "p_value": 0.7, **shared},
        {"number": "84", "lag": 7, "state": 1, "count": 3, "base_count": 33, "conditional_rate": 3 / 33,
         "p_value": 0.002, **shared},
    ]).to_csv(path, index=False)
    text = _lag_dependency(path)
    first, second = _rows(text)
    assert first[1:7] == ["7 kỳ trước có về → **`84`**", "9.09%", "3/33", "1.00%", "1.00%", "0.91"]
    assert first[7] == "Chưa có bằng chứng lệch khỏi mức nền"
    assert second[1] == "28 kỳ trước không về → **`08`**"
    assert "trên 2 ô" in text.splitlines()[0]


def test_the_repeat_table_reads_evidence_instead_of_claiming_persistence() -> None:
    import pandas as pd

    from pages.build_markdown_dashboard_v3 import _markov

    text = _markov(pd.DataFrame([
        {"number": "52", "prev1_total": 1000, "prev1_curr1": 283, "lift": 1.19, "baseline_rate": 0.249,
         "posterior_rate": 0.249, "p_value": 0.007, "q_value_fdr": 0.68},
        {"number": "73", "prev1_total": 1000, "prev1_curr1": 400, "lift": 1.9, "baseline_rate": 0.236,
         "posterior_rate": 0.31, "p_value": 1e-9, "q_value_fdr": 1e-7},
    ]))
    first, second = _rows(text)
    assert first[1:4] == ["có về → **`73`** về lại kỳ sau", "40.00%", "400/1000"] and first[7] == "Qua FDR 5%"
    assert second[4:6] == ["24.90%", "24.90%"] and second[7] == "Chưa có bằng chứng lệch khỏi mức nền"


def test_the_dynamics_score_is_never_printed_as_a_probability() -> None:
    import pandas as pd

    from pages.build_markdown_dashboard_v3 import _dynamics

    frame = pd.DataFrame({"number": range(100), "number_str": [f"{x:02d}" for x in range(100)],
                          "prob": [0.01] * 79 + [0.0117] + [0.01] * 20, "baseline_prob": [0.01] * 100})
    text = _dynamics(frame, "Điểm động lực Đặc Biệt")
    assert "%" not in text and "không phải xác suất" in text.splitlines()[0]
    (number, score), *_ = [row[1:3] for row in _rows(text)]
    assert (number, score) == ("**79**", "1.170")
