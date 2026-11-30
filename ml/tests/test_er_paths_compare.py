"""K5: iki ``er_paths`` raporunun karsilastirilmasi (Test 299-301)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ML = HERE.parent
if str(ML) not in sys.path:
    sys.path.insert(0, str(ML))

import er_paths  # noqa: E402


def _report(
    *,
    model: str = "m.onnx",
    case_count: int = 1000,
    corpus: str = "v2",
    split: str = "all",
    plies: int = 2,
    means: dict[str, tuple[float, float]] | None = None,
) -> dict:
    means = means or {
        "policy": (0.02, 0.002),
        "value": (0.04, 0.003),
        "search1": (0.02, 0.0015),
    }
    return {
        "model": model,
        "referee": {"command": "eval", "column": str(plies), "plies": plies, "prob": "equity"},
        "caseCount": case_count,
        "corpus": corpus,
        "split": split,
        "paths": {
            p: {"path": p, "mean": m, "standardError": se, "count": case_count}
            for p, (m, se) in means.items()
        },
    }


def test_299_compare_reports_rows_and_z():
    """Fark ve iki ornekli z dogru hesaplanir; esik |z| >= 1.96."""
    control = _report(means={"value": (0.040, 0.003), "search1": (0.020, 0.0015)})
    treatment = _report(means={"value": (0.030, 0.003), "search1": (0.020, 0.0015)})
    result = er_paths.compare_reports(control, treatment)
    rows = {r["path"]: r for r in result["rows"]}
    assert set(rows) == {"value", "search1"}
    assert rows["value"]["diff"] == pytest.approx(-0.010)
    assert rows["value"]["se"] == pytest.approx((0.003**2 + 0.003**2) ** 0.5)
    assert rows["value"]["z"] == pytest.approx(-0.010 / (0.003 * 2**0.5))
    assert rows["value"]["significant"] is True
    assert rows["search1"]["diff"] == pytest.approx(0.0)
    assert rows["search1"]["significant"] is False
    assert result["anySignificant"] is True


def test_300_compare_reports_rejects_mismatched_design():
    """Korpus/vaka/plies farki karsilastirmayi gecersiz kilar (Kural 7)."""
    base = _report()
    with pytest.raises(er_paths.CompareError):
        er_paths.compare_reports(base, _report(case_count=999))
    with pytest.raises(er_paths.CompareError):
        er_paths.compare_reports(base, _report(corpus="legacy-v1"))
    with pytest.raises(er_paths.CompareError):
        er_paths.compare_reports(base, _report(split="val"))
    with pytest.raises(er_paths.CompareError):
        er_paths.compare_reports(base, _report(plies=0))
    # Ortak yol yoksa karsilastirma anlamsizdir; kismi ortusme serbesttir.
    with pytest.raises(er_paths.CompareError):
        er_paths.compare_reports(
            _report(means={"policy": (0.02, 0.002)}),
            _report(means={"value": (0.04, 0.003)}),
        )


def test_301_compare_markdown_reports_no_effect():
    """Anlamli fark yoksa markdown bunu acikca soyler."""
    control = _report(means={"value": (0.040, 0.003)})
    treatment = _report(means={"value": (0.0401, 0.003)})
    result = er_paths.compare_reports(
        control, treatment, label_control="KL=0", label_treatment="KL=0,5"
    )
    md = er_paths.build_compare_markdown(result)
    assert "KL=0" in md and "KL=0,5" in md
    assert "| `value` | 0.040000 | 0.040100 |" in md
    assert "Hicbir yol anlamli degismedi" in md
    assert result["anySignificant"] is False


# ----------------------------------------------------------------------
# F8-09: eslesmis (paired) yol karsilastirmasi
# ----------------------------------------------------------------------


def _paired_report(control: list[float], treatment: list[float]) -> dict:
    return {
        "caseCount": len(control),
        "caseNames": ["c%d" % i for i in range(len(control))],
        "caseLosses": {"search1": control, "search3t": treatment},
    }


def test_f809_paired_path_test_detects_improvement() -> None:
    control = [0.05, 0.04, 0.06, 0.03, 0.05, 0.04, 0.05, 0.06]
    treatment = [0.00, 0.00, 0.01, 0.00, 0.00, 0.00, 0.01, 0.00]
    result = er_paths.paired_path_test(
        _paired_report(control, treatment), "search1", "search3t", resamples=2000
    )
    assert result["n"] == 8
    assert result["meanControl"] == pytest.approx(0.0475)
    assert result["meanTreatment"] == pytest.approx(0.0025)
    assert result["meanDiff"] == pytest.approx(0.045)
    assert result["excludesZero"] is True
    assert result["ciLowDiff"] > 0.0


def test_f809_paired_path_test_identical_paths_exclude_nothing() -> None:
    same = [0.01, 0.02, 0.03, 0.04]
    result = er_paths.paired_path_test(
        _paired_report(same, list(same)), "search1", "search3t", resamples=2000
    )
    assert result["meanDiff"] == pytest.approx(0.0)
    assert result["excludesZero"] is False


def test_f809_paired_path_test_requires_per_case_losses() -> None:
    with pytest.raises(er_paths.PairedError):
        er_paths.paired_path_test({"caseLosses": {}}, "search1", "search3t")


def test_f809_paired_path_test_rejects_length_mismatch() -> None:
    report = {"caseLosses": {"search1": [0.1, 0.2], "search3t": [0.1]}}
    with pytest.raises(er_paths.PairedError):
        er_paths.paired_path_test(report, "search1", "search3t")


def test_f809_paired_path_test_rejects_single_case() -> None:
    report = {"caseLosses": {"search1": [0.1], "search3t": [0.0]}}
    with pytest.raises(er_paths.PairedError):
        er_paths.paired_path_test(report, "search1", "search3t")


def test_f809_paired_markdown_reports_ci_and_verdict() -> None:
    control = [0.05, 0.04, 0.06, 0.03]
    treatment = [0.00, 0.00, 0.01, 0.00]
    result = er_paths.paired_path_test(
        _paired_report(control, treatment), "search1", "search3t", resamples=2000
    )
    text = er_paths.build_paired_markdown(result)
    assert "search1" in text
    assert "search3t" in text
    assert "Sifiri disliyor | evet" in text


def test_f809_parser_accepts_paired_subcommand() -> None:
    parser = er_paths.build_parser()
    args = parser.parse_args(["paired", "--report", "r.json"])
    assert args.command == "paired"
    assert args.control == "search1"
    assert args.treatment == "search3t"
