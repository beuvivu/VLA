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
        "Cặp LOTO cùng về nhiều nhất",
        "Phòng chiến lược",
        "chấm trên cả sổ so với quay công bằng",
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
    for claim in ("Xác suất động lực", "Độ nâng chuyển tiếp", "duy trì dương", "Tín hiệu tăng so với nền", "Đồng xuất hiện"):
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


def test_the_pair_table_sets_the_top_pair_beside_what_fair_draws_give() -> None:
    import pandas as pd

    from core.xsmb_domain import pair_chance_maximum
    from draw_law_helpers import BOTH
    from pages.build_markdown_dashboard_v3 import _loto_pairs

    mean, (low, high) = pair_chance_maximum(1000)
    expected = 1000 * BOTH
    text = _loto_pairs(pd.DataFrame({"pair": ["12-68", "49-54", "10-13"], "count": [high, high + 1, low - 5]}), 1000)
    rows, note = _rows(text), text.splitlines()[0]
    assert [row[1] for row in rows] == ["**49-54**", "**12-68**", "**10-13**"]
    assert [row[4].split()[0] for row in rows] == ["Vượt", "Trong", "Trong"]
    assert rows[0][2:4] == [f"{high + 1} kỳ", f"kỳ vọng {expected:.1f} · {(high + 1) / expected:.2f}×"]
    assert f"đúng 1000 kỳ thì cặp đứng đầu cùng về trung bình {mean:.0f} kỳ, 90% số lần trong khoảng {low}–{high}" in note
    assert "mỗi kỳ chỉ có một số" in note
    assert _loto_pairs(pd.DataFrame(), 1000) == _loto_pairs(pd.DataFrame({"pair": ["1"], "count": [2]}), 0) == "_Chưa có dữ liệu._"


def test_the_dynamics_score_is_never_printed_as_a_probability() -> None:
    import pandas as pd

    from pages.build_markdown_dashboard_v3 import _dynamics

    frame = pd.DataFrame({"number": range(100), "number_str": [f"{x:02d}" for x in range(100)],
                          "prob": [0.01] * 79 + [0.0117] + [0.01] * 20, "baseline_prob": [0.01] * 100})
    text = _dynamics(frame, "Điểm động lực Đặc Biệt")
    assert "%" not in text and "không phải xác suất" in text.splitlines()[0]
    (number, score), *_ = [row[1:3] for row in _rows(text)]
    assert (number, score) == ("**79**", "1.170")


def test_the_strategy_table_prints_hits_beside_chance_and_the_verdict_of_the_gate(tmp_path: Path) -> None:
    import pandas as pd

    from pages.build_markdown_dashboard_v3 import _strategy

    path = tmp_path / "strategy.csv"
    shared = {"full_expected": 123.75, "full_lift": 1.188, "recent_lift": 1.583, "full_p_value": 0.021}
    pd.DataFrame([
        {"strategy": "Lô rơi", "full_hits": 300, "full_q_value_fdr": 0.002, "research_gate_pass": True, **shared},
        {"strategy": "Vị trí tail-tail plurality", "full_hits": 147, "full_q_value_fdr": 0.26,
         "research_gate_pass": False, **shared},
    ]).to_csv(path, index=False)
    first, second = _rows(_strategy(path))
    assert first[1:3] == ["Lô rơi", "300 / 123.8"] and first[-1] == "Đáng xem tiếp"
    assert second[1:] == ["Đồng thuận vị trí đuôi–đuôi", "147 / 123.8", "1.188", "1.583", "0.0210", "0.26",
                          "Chưa có bằng chứng khác chọn bừa"]
    pd.DataFrame([{"strategy": "Lô rơi", "holdout_lift": 1.61, "holdout_q_value_fdr": 0.01, "research_gate_pass": True}]
                 ).to_csv(path, index=False)
    assert _strategy(path) == "_Chưa có dữ liệu._"


def test_the_hazard_table_drops_gaps_nobody_saw_and_sets_each_rate_beside_the_base() -> None:
    import pandas as pd

    from pages.build_markdown_dashboard_v3 import _hazard_table

    frame = pd.DataFrame([
        {"gap": 0, "denom": 0, "hits": 0, "hazard": 0.0},
        {"gap": 1, "denom": 4292, "hits": 45, "hazard": 45 / 4292},
        {"gap": 2, "denom": 4000, "hits": 80, "hazard": 0.02},
        {"gap": 26, "denom": 3000, "hits": 30, "hazard": 0.01},
    ])
    assert _hazard_table(frame) == "_Chưa có dữ liệu._"
    first, second = _rows(_hazard_table(frame.assign(baseline_rate=0.01)))
    assert first[:5] == ["1", "1.05%", "45 / 4292", "1.00%", "Ngang nền trong sai số"]
    assert second[:5] == ["2", "2.00%", "80 / 4000", "1.00%", "Lệch nền quá 3 sai số chuẩn"]
    assert [row[3] for row in _rows(_hazard_table(frame.assign(baseline_rate=0.2377)))] == ["23.77%", "23.77%"]
