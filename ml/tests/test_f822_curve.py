"""F8-22 yakinsama egrisi analizinin testleri."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import f822_curve as curve


def _write_run(tmp_path: Path, history, **overrides) -> Path:
    run = tmp_path / "run"
    run.mkdir()
    report = {
        "profile": "large",
        "steps": 150_000,
        "stepsRun": history[-1][0] if history else 0,
        "stoppedEarly": False,
        "earlyStopRatio": 1.0,
        "bestStep": min(history, key=lambda p: p[1])[0] if history else 0,
        "bestValCe": min(ce for _, ce in history) if history else None,
        "lr": 0.001,
        "lrFinalRatio": 0.1,
        "valHistory": [{"step": s, "ce": ce} for s, ce in history],
    }
    report.update(overrides)
    (run / "train_report.json").write_text(json.dumps(report), encoding="utf-8")
    return run


# --- cosine_lr -------------------------------------------------------------


def test_cosine_lr_hits_both_ends():
    assert curve.cosine_lr(0, 1000, 0.001, 0.1) == pytest.approx(0.001)
    assert curve.cosine_lr(1000, 1000, 0.001, 0.1) == pytest.approx(0.0001)


def test_cosine_lr_is_monotone_decreasing():
    values = [curve.cosine_lr(s, 1000, 0.001, 0.1) for s in range(0, 1001, 50)]
    assert all(a >= b for a, b in zip(values, values[1:]))


def test_cosine_lr_clamps_out_of_range_steps():
    assert curve.cosine_lr(-5, 1000, 0.001, 0.1) == pytest.approx(0.001)
    assert curve.cosine_lr(5000, 1000, 0.001, 0.1) == pytest.approx(0.0001)


def test_cosine_lr_handles_zero_total():
    assert curve.cosine_lr(10, 0, 0.001, 0.1) == pytest.approx(0.001)


def test_cosine_lr_slower_schedule_is_higher_at_same_step():
    """150k programi ayni adimda 40k programindan yuksek LR'de olmali."""
    fast = curve.cosine_lr(40_000, 40_000, 0.001, 0.1)
    slow = curve.cosine_lr(40_000, 150_000, 0.001, 0.1)
    assert slow > fast * 5


# --- at_step ---------------------------------------------------------------


def test_at_step_returns_exact_measurement():
    history = [(1000, 0.5), (2000, 0.4), (3000, 0.3)]
    assert curve.at_step(history, 2000) == pytest.approx(0.4)


def test_at_step_returns_last_value_at_or_below():
    history = [(1000, 0.5), (2000, 0.4), (3000, 0.3)]
    assert curve.at_step(history, 2500) == pytest.approx(0.4)


def test_at_step_returns_none_beyond_run_length():
    """Kosu 40.000'de bittiyse 150.000 icin deger uydurulmamali."""
    history = [(1000, 0.5), (40_000, 0.1)]
    assert curve.at_step(history, 150_000) is None
    assert curve.at_step(history, 40_001) is None


def test_at_step_returns_none_for_empty_history():
    assert curve.at_step([], 1000) is None


def test_at_step_returns_none_before_first_measurement():
    assert curve.at_step([(1000, 0.5)], 500) is None


# --- knee ------------------------------------------------------------------


def test_knee_absent_when_curve_keeps_falling():
    history = [(s, 1.0 - s / 10_000.0) for s in range(1000, 10_001, 1000)]
    assert curve.knee(history, 0.0005)["available"] is False


def test_knee_found_where_curve_flattens():
    history = [(1000, 0.50), (2000, 0.40), (3000, 0.30), (4000, 0.30), (5000, 0.30)]
    info = curve.knee(history, 0.0005)
    assert info["available"] is True
    assert info["step"] == 3000
    assert info["remainingGain"] == pytest.approx(0.0)


def test_knee_ignores_early_rise():
    """CE once yukselip sonra duzlestiginde diz noktasi yukselise takilmamali."""
    history = [(1000, 0.30), (2000, 0.35), (3000, 0.20), (4000, 0.20), (5000, 0.20)]
    info = curve.knee(history, 0.0005)
    assert info["available"] is True
    assert info["step"] == 3000


def test_knee_eps_controls_position():
    """Gevsek esik daha erken, siki esik daha gec bir diz noktasi verir."""
    history = [
        (1000, 0.50),
        (2000, 0.40),
        (3000, 0.30),
        (4000, 0.295),
        (5000, 0.290),
        (6000, 0.290),
        (7000, 0.290),
    ]
    loose = curve.knee(history, 0.02)
    tight = curve.knee(history, 0.0001)
    assert loose["available"] and tight["available"]
    assert loose["step"] == 3000
    assert tight["step"] == 5000


def test_knee_needs_two_points():
    assert curve.knee([(1000, 0.5)], 0.0005)["available"] is False


# --- build_report ----------------------------------------------------------


def test_build_report_omits_checkpoints_beyond_run(tmp_path):
    history = [(s, 0.2 - s / 1_000_000.0) for s in range(1000, 40_001, 1000)]
    payload = curve.build_report(_write_run(tmp_path, history, steps=40_000))
    steps = [point["step"] for point in payload["curve"]]
    assert steps == [10_000, 20_000, 40_000]


def test_build_report_includes_all_checkpoints_for_long_run(tmp_path):
    history = [(s, 0.2 - s / 1_000_000.0) for s in range(1000, 150_001, 1000)]
    payload = curve.build_report(_write_run(tmp_path, history))
    assert [point["step"] for point in payload["curve"]] == list(curve.CHECKPOINTS)


def test_build_report_curve_carries_learning_rate(tmp_path):
    history = [(s, 0.2 - s / 1_000_000.0) for s in range(1000, 150_001, 1000)]
    payload = curve.build_report(_write_run(tmp_path, history))
    lrs = [point["lr"] for point in payload["curve"]]
    assert all(a >= b for a, b in zip(lrs, lrs[1:]))
    assert lrs[-1] == pytest.approx(0.0001, rel=1e-3)


def test_build_report_gain_against_f821_mean(tmp_path):
    history = [(1000, 0.2), (2000, 0.1)]
    payload = curve.build_report(_write_run(tmp_path, history, steps=2000))
    expected = 1.0 - 0.1 / (sum(curve.F821_BEST_VAL_CE) / 3)
    assert payload["gainVsF821"] == pytest.approx(expected, rel=1e-5)


def test_build_report_without_er_file(tmp_path):
    payload = curve.build_report(_write_run(tmp_path, [(1000, 0.2), (2000, 0.1)]))
    assert payload["er"] is None


def test_build_report_reads_er_file(tmp_path):
    run = _write_run(tmp_path, [(1000, 0.2), (2000, 0.1)])
    er = {
        "overall": {"er": 0.006351},
        "byPhase": {"contact": {"er": 0.007319}, "race": {"er": 0.002593}},
        "corpus": "C:/x/artifacts/reference_corpus_v3.json",
        "split": "test",
        "plies": 2,
    }
    (run / "er.json").write_text(json.dumps(er), encoding="utf-8")
    payload = curve.build_report(run)
    assert payload["er"]["overall"] == pytest.approx(0.006351)
    assert payload["er"]["byPhase"]["race"] == pytest.approx(0.002593)
    assert payload["er"]["corpus"] == "reference_corpus_v3.json"
    assert payload["er"]["split"] == "test"
    assert payload["er"]["plies"] == 2


def test_render_markdown_labels_er_corpus(tmp_path):
    run = _write_run(tmp_path, [(1000, 0.2), (2000, 0.1)])
    er = {
        "overall": {"er": 0.006351},
        "byPhase": {"contact": {"er": 0.007319}},
        "corpus": "C:/x/artifacts/reference_corpus_v3.json",
        "split": "test",
        "plies": 2,
    }
    (run / "er.json").write_text(json.dumps(er), encoding="utf-8")
    text = curve.render_markdown(curve.build_report(run))
    assert "## ER (reference_corpus_v3.json, test ayrimi, 2-ply)" in text


def test_build_report_reports_all_knee_epsilons(tmp_path):
    payload = curve.build_report(_write_run(tmp_path, [(1000, 0.2), (2000, 0.1)]))
    assert set(payload["knees"]) == {str(eps) for eps in curve.KNEE_EPSILONS}


# --- render_markdown -------------------------------------------------------


def test_render_markdown_has_all_sections(tmp_path):
    run = _write_run(tmp_path, [(s, 0.2 - s / 1_000_000.0) for s in range(1000, 150_001, 1000)])
    er = {"overall": {"er": 0.006351}, "byPhase": {"contact": {"er": 0.007319}}}
    (run / "er.json").write_text(json.dumps(er), encoding="utf-8")
    text = curve.render_markdown(curve.build_report(run))
    for heading in ("## Dogrulama CE egrisi", "## Karsilastirma", "## Diz noktasi", "## ER"):
        assert heading in text
    assert "Yontem uyarisi" in text


def test_render_markdown_omits_er_section_without_er(tmp_path):
    payload = curve.build_report(_write_run(tmp_path, [(1000, 0.2), (2000, 0.1)]))
    assert "## ER" not in curve.render_markdown(payload)


def test_render_markdown_reports_er_ratio_against_f821_seed0(tmp_path):
    run = _write_run(tmp_path, [(1000, 0.2), (2000, 0.1)])
    er = {"overall": {"er": curve.F821_S0_ER * 2.0}, "byPhase": {}}
    (run / "er.json").write_text(json.dumps(er), encoding="utf-8")
    text = curve.render_markdown(curve.build_report(run))
    assert "Oran: **2.0000** (+100.0 %)" in text
    assert "## Sonuc" in text


def test_render_markdown_marks_missing_knee(tmp_path):
    history = [(s, 1.0 - s / 10_000.0) for s in range(1000, 10_001, 1000)]
    payload = curve.build_report(_write_run(tmp_path, history, steps=10_000))
    assert "**yok**" in curve.render_markdown(payload)


# --- main ------------------------------------------------------------------


def test_main_writes_json_and_markdown(tmp_path):
    run = _write_run(tmp_path, [(1000, 0.2), (2000, 0.1)])
    out = tmp_path / "out" / "curve.json"
    md = tmp_path / "out" / "curve.md"
    assert curve.main(["--run", str(run), "--out", str(out), "--md", str(md)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["version"] == 1
    assert md.read_text(encoding="utf-8").startswith("# F8-22")
