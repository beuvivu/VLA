from __future__ import annotations

import ast
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BALLS = re.compile(r"\b(27|LOTO_DRAWS_PER_DAY|LOTO_PER_DRAW|LOTO_PRIZE_SLOTS|DRAWS_PER_DAY)\b")
SCRIPT = re.compile(r"Math\.pow\(\s*0?\.9[89]\b|\b0?\.9[89]\s*\*\*")
PRINTED = re.compile(r"0,9[89]\)?²⁷|\b23,7[67]\b|\b0[.,]2376\d*\b|\b0[.,]0548\d*\b|\b0[.,]02974\d*\b")


def independent_ball_formulas(source: str) -> Iterator[int]:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow) and BALLS.search(ast.unparse(node.right)):
            yield node.lineno
        if isinstance(node, ast.Call):
            name = ast.unparse(node.func)
            given = [*node.args, *(k.value for k in node.keywords)]
            if re.search(r"\bbinom", name) and any(BALLS.fullmatch(ast.unparse(a)) for a in given):
                yield node.lineno
            if name.endswith((".integers", ".multinomial")) and any(BALLS.search(ast.unparse(a)) for a in given):
                yield node.lineno


@pytest.mark.parametrize("sample", [
    "rate = 1 - 0.99 ** 27",
    "rate = 1.0 - (1.0 - k * UNIFORM_TWO_DIGIT_RATE) ** LOTO_DRAWS_PER_DAY",
    "tail = stats.binom.sf(1, LOTO_PER_DRAW, 0.01)",
    "tail = binom.pmf(j, 27, p)",
    "draws = rng.integers(0, 100, size=(n, LOTO_DRAWS_PER_DAY))",
    "counts = rng.multinomial(27, np.full(100, 0.01))",
])
def test_the_rule_catches_a_formula_of_independent_balls(sample: str) -> None:
    assert list(independent_ball_formulas(sample)) == [1]


@pytest.mark.parametrize("sample", [
    "rate = 1 - 0.99 ** LOTO_DRAWS_PER_STATION",
    "size = 10 ** width",
    "p = binom.sf(hits - 1, trials, base)",
    "values = rng.integers(0, 100, size=rows)",
    "mean = 27 / 100",
])
def test_the_rule_leaves_other_arithmetic_alone(sample: str) -> None:
    assert not list(independent_ball_formulas(sample))


def test_the_text_rules_catch_the_old_numbers() -> None:
    for text in ("1 − 0,99²⁷", "1 − (0,99)²⁷ ≈ 23,77%", "tổng 23,76", "0.23765728565289646", "0.0548824", "0,029746"):
        assert PRINTED.search(text), text
    for text in ("1 − 0,99¹⁸", "23,82%", "0.23817", "123,77", "0.05512", "0,0294"):
        assert not PRINTED.search(text), text
    assert SCRIPT.search("1 - Math.pow(0.99, TOTAL)") and SCRIPT.search("0.98 ** n") and not SCRIPT.search("Math.pow(10, 2)")


def test_no_source_computes_the_rate_of_a_number_with_independent_balls() -> None:
    files = sorted((ROOT / "src").rglob("*.py"))
    assert len(files) > 150
    found = [f"{path.relative_to(ROOT)}:{line}" for path in files
             for line in independent_ball_formulas(path.read_text(encoding="utf-8"))]
    assert not found, found


def test_no_script_or_page_text_keeps_the_old_rate() -> None:
    scripts = [*sorted((ROOT / "src").rglob("*.js")), *sorted((ROOT / "docs" / "assets").glob("*.js"))]
    sources = [*sorted((ROOT / "src").rglob("*.py")), *sorted((ROOT / "src" / "web" / "templates").glob("*"))]
    assert len(scripts) > 20
    found = [str(path.relative_to(ROOT)) for path in scripts if SCRIPT.search(path.read_text(encoding="utf-8"))]
    found += [str(path.relative_to(ROOT)) for path in [*scripts, *sources]
              if path.is_file() and PRINTED.search(path.read_text(encoding="utf-8"))]
    assert not found, found
    pages = sorted((ROOT / "docs").glob("*.html"))
    assert len(pages) > 40
    kept = [path.name for path in pages if re.search(r"0,9[89]\)?²⁷", path.read_text(encoding="utf-8"))]
    assert not kept, kept
