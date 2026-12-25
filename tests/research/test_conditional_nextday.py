from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from research import conditional_nextday
from research.conditional_nextday import compute_loto_nextday_given_special, current_special_rows
from stats.conditional_matrices import build_conditional_tables

ROOT = Path(__file__).resolve().parents[2]


def _two(dates: list[str]) -> pd.DataFrame:
    cols = ["special"] + [f"p{i}" for i in range(1, 27)]
    rows = []
    for t, d in enumerate(dates):
        vals = [(10 * t + i) % 100 for i in range(27)]
        vals[0] = t % 2
        rows.append({"date": d, **dict(zip(cols, vals, strict=True))})
    return pd.DataFrame(rows)


def test_conditional_matrix_has_probabilities_and_fdr():
    dates = pd.date_range("2026-01-01", periods=50, freq="D").strftime("%Y-%m-%d").tolist()
    out = compute_loto_nextday_given_special(_two(dates), prior_strength=20.0)
    assert not out.empty
    assert set(out["special"].unique()) == {0, 1}
    assert out["p_raw"].between(0, 1).all()
    assert out["p_eb"].between(0, 1).all()
    assert out["baseline"].between(0, 1).all()
    assert out["p_value"].between(0, 1).all()
    assert out["q_value_fdr"].between(0, 1).all()
    assert np.allclose(out["p"], out["p_raw"])


def test_missing_calendar_day_is_not_treated_as_next_day_pair():
    full_dates = ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"]
    gap_dates = ["2026-01-01", "2026-01-02", "2026-01-04"]
    full = compute_loto_nextday_given_special(_two(full_dates), prior_strength=0.0)
    gap = compute_loto_nextday_given_special(_two(gap_dates), prior_strength=0.0)

    full_trials = int(full.loc[full["special"] == 1, "trials"].iloc[0])
    gap_state = gap[gap["special"] == 1]
    assert full_trials == 1
    assert gap_state.empty


def test_empirical_bayes_probability_shrinks_toward_baseline():
    dates = pd.date_range("2026-01-01", periods=40, freq="D").strftime("%Y-%m-%d").tolist()
    raw = compute_loto_nextday_given_special(_two(dates), prior_strength=0.0)
    shrunk = compute_loto_nextday_given_special(_two(dates), prior_strength=100.0)
    key = ["special", "number"]
    merged = raw.merge(shrunk, on=key, suffixes=("_raw0", "_shrunk"))
    distance_raw = (merged["p_eb_raw0"] - merged["baseline_raw0"]).abs()
    distance_shrunk = (merged["p_eb_shrunk"] - merged["baseline_shrunk"]).abs()
    assert (distance_shrunk <= distance_raw + 1e-12).all()


def _noise_two(days: int, seed: int = 4) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    cols = ["special"] + [f"p{i}" for i in range(1, 27)]
    dates = pd.date_range("2020-01-01", periods=days, freq="D").strftime("%Y-%m-%d")
    rows = []
    for d in dates:
        vals = rng.integers(0, 100, size=27).tolist()
        rows.append({"date": d, **dict(zip(cols, vals, strict=True))})
    return pd.DataFrame(rows)


def _always_after(two: pd.DataFrame, special: int, number: int) -> pd.DataFrame:
    after = np.flatnonzero(two["special"].to_numpy()[:-1] == special) + 1
    two.loc[after, "p1"] = number
    return two


@pytest.mark.parametrize(("days", "seed"), [(500, 4), (500, 5), (1500, 0), (1500, 1), (1500, 2)])
def test_the_luckiest_cell_of_a_fair_history_reads_its_base(days, seed) -> None:
    out = compute_loto_nextday_given_special(_noise_two(days, seed))
    assert out["special"].nunique() > 90
    assert (out["p_raw"] / out["baseline"]).max() > 2 and not out["fdr_05"].any()
    np.testing.assert_array_equal(out["p_eb"], out["baseline"])


@pytest.mark.parametrize("seed", [4, 8])
def test_one_learned_strength_serves_the_whole_table(seed) -> None:
    out = compute_loto_nextday_given_special(_always_after(_noise_two(900, seed), 42, 17))
    assert out["prior_strength"].nunique() == 1 and 60 < out["prior_strength"].iloc[0] < 10_000
    expected = (out["hits"] + out["prior_strength"] * out["baseline"]) / (out["trials"] + out["prior_strength"])
    np.testing.assert_allclose(out["p_eb"], expected, rtol=1e-12)


def test_a_cell_at_exactly_the_fdr_level_is_not_counted(monkeypatch) -> None:
    measured = conditional_nextday.cell_evidence

    def at_the_level(*args, **kwargs):
        evidence = measured(*args, **kwargs)
        return replace(evidence, q_value=np.full_like(evidence.q_value, 0.05))

    monkeypatch.setattr(conditional_nextday, "cell_evidence", at_the_level)
    out = compute_loto_nextday_given_special(_noise_two(200))
    assert (out["q_value_fdr"] == 0.05).all() and not out["fdr_05"].any()


def _sparse(two: pd.DataFrame) -> pd.DataFrame:
    counts = np.zeros((len(two), 100), dtype=int)
    for i, row in enumerate(two.drop(columns="date").to_numpy(dtype=int)):
        np.add.at(counts[i], row, 1)
    out = pd.DataFrame(counts, columns=list(range(100)))
    out.insert(0, "date", two["date"])
    return out


@pytest.mark.parametrize("planted", [False, True])
def test_a_cell_reads_the_same_here_and_in_the_published_matrix(planted) -> None:
    two = _noise_two(900, seed=9)
    if planted:
        two = _always_after(two, 42, 17)
    two = two.drop(index=[200, 555]).reset_index(drop=True)
    ours = compute_loto_nextday_given_special(two).set_index(["special_str", "number_str"])
    theirs = build_conditional_tables(two[["date", "special"]], _sparse(two), top=10**6)[0]
    assert len(theirs) > 5000
    same = ours.loc[list(zip(theirs["prev_special_2d"], theirs["next_loto"], strict=True))]
    for mine, other in {"hits": "count", "trials": "base_count", "p_raw": "conditional_rate", "p_eb": "posterior_rate",
                        "baseline": "baseline_rate", "p_value": "p_value", "q_value_fdr": "q_value_fdr"}.items():
        np.testing.assert_allclose(same[mine].to_numpy(dtype=float), theirs[other].to_numpy(dtype=float), rtol=1e-12)
    if planted:
        top = ours.reset_index().sort_values("p_value", kind="stable").iloc[0]
        assert (top["special"], top["number"], bool(top["fdr_05"])) == (42, 17, True)
        shown = current_special_rows(ours.reset_index(), 42, 20)
        assert int(shown.iloc[0]["number"]) == 17 and shown["p_value"].is_monotonic_increasing


def test_tied_cells_put_more_hits_then_the_smaller_number_first() -> None:
    rows = pd.DataFrame({"special": [3, 3, 3, 3, 8], "number": [9, 4, 7, 1, 0], "hits": [5, 5, 6, 2, 9],
                         "p_value": [0.5, 0.5, 0.5, 0.01, 0.001]})
    assert current_special_rows(rows, 3, 20)["number"].tolist() == [1, 7, 4, 9]
    assert current_special_rows(rows, 3, 2)["number"].tolist() == [1, 7]


def test_no_caller_forces_a_hand_set_strength() -> None:
    callers = [ROOT / "src" / "pipeline.py", *sorted((ROOT / "scripts").rglob("*.sh")),
               *sorted((ROOT / ".github" / "workflows").glob("*.yml"))]
    text = {path: path.read_text(encoding="utf-8") for path in callers}
    assert sum("conditional_nextday.py" in body for body in text.values()) >= 2
    forced = re.compile(r"conditional_nextday\.py[^\n]*prior-strength")
    assert forced.search('_py("src/research/conditional_nextday.py", "--top", "20", "--prior-strength", "60")')
    assert not [path.name for path, body in text.items() if forced.search(body)]


def test_an_explicit_number_is_used_verbatim_for_every_special() -> None:
    out = compute_loto_nextday_given_special(_noise_two(300), prior_strength=60.0)
    assert (out["prior_strength"] == 60.0).all()
    merged = out.set_index(["special", "number"])
    expected = (merged["hits"] + 60.0 * merged["baseline"]) / (merged["trials"] + 60.0)
    np.testing.assert_allclose(merged["p_eb"].to_numpy(), expected.to_numpy())


def _conditional_oracle_risks(seed: int, *, planted: bool) -> dict[str, float]:
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, 100, size=(900, 27))
    truth = np.full((100, 100), 1.0 - 0.99 ** 27)
    if planted:
        for day in range(len(draws) - 1):
            if draws[day, 0] == 42:
                draws[day + 1, 1:] = rng.integers(0, 20, size=26)
        truth[42, :20] = 1.0 - 0.99 * 0.95 ** 26
        truth[42, 20:] = 0.01
    frame = pd.DataFrame(draws, columns=["special", *[f"p{i}" for i in range(1, 27)]])
    frame["date"] = pd.date_range("2020-01-01", periods=len(frame)).strftime("%Y-%m-%d")
    fitted = compute_loto_nextday_given_special(frame.iloc[:700])
    baseline = fitted.groupby("number")["baseline"].first().reindex(range(100)).to_numpy()
    source = fitted["special"].to_numpy(dtype=int)
    number = fitted["number"].to_numpy(dtype=int)
    hits = fitted["hits"].to_numpy(dtype=float)
    trials = fitted["trials"].to_numpy(dtype=float)
    values = {
        "learned": fitted["p_eb"].to_numpy(),
        "empirical": fitted["p_raw"].to_numpy(),
        "hand60": (hits + 60.0 * fitted["baseline"].to_numpy()) / (trials + 60.0),
    }
    predictions = {"pooled": np.tile(baseline, (100, 1))}
    for name, probabilities in values.items():
        grid = np.tile(baseline, (100, 1))
        grid[source, number] = probabilities
        predictions[name] = grid
    risks = {name: float(np.mean((prob - truth) ** 2)) for name, prob in predictions.items()}
    risks.update({f"{name}_signal_row": float(np.mean((prob[42] - truth[42]) ** 2))
                  for name, prob in predictions.items()})
    return risks


def test_learned_shrinks_null_risk_against_empirical_rates_across_seeds() -> None:
    risks = [_conditional_oracle_risks(seed, planted=False) for seed in range(20)]
    difference = [row["learned"] - row["empirical"] for row in risks]
    assert np.mean(difference) < 0.0


def test_learned_moves_toward_a_planted_dependence_without_paying_for_it_elsewhere() -> None:
    risks = [_conditional_oracle_risks(seed, planted=True) for seed in range(20)]
    for baseline in ("pooled", "hand60"):
        assert np.mean([row["learned"] - row[baseline] for row in risks]) < 0.0
    assert np.mean([row["learned_signal_row"] - row["pooled_signal_row"] for row in risks]) < 0.0


def test_manifest_records_whether_the_strength_was_learned(tmp_path) -> None:
    import json
    import subprocess
    import sys
    from pathlib import Path

    repo = Path(__file__).resolve().parents[2]
    out = tmp_path / "cond"
    subprocess.run(
        [sys.executable, str(repo / "src" / "research" / "conditional_nextday.py"),
         "--out-dir", str(out), "--top", "3"],
        cwd=repo, check=True, capture_output=True,
    )
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["prior_strength_learned"] is True
    assert manifest["prior_strength"] == pd.read_csv(out / "current_special_next_loto.csv")["prior_strength"].iloc[0]
