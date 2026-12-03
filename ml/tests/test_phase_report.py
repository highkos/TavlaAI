"""F8-15: faz uzmani raporunun testleri."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import phase_report


def _eval(positions=100, er=0.004, top1=0.8, value_mse=0.01):
    return {
        "positions": positions,
        "er": er,
        "erPositions": positions,
        "top1": top1,
        "valueMse": value_mse,
    }


def _write(root: Path, run: str, group: str, payload, seed: str = "seed0") -> Path:
    directory = root / ("f815_%s" % (run,)) / seed
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / ("eval_%s.json" % (group,))
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _tree(root: Path, *, control_er=0.004, expert_er=0.003) -> Path:
    for group in phase_report.GROUPS:
        _write(root, "control", group, _eval(er=control_er))
        _write(root, "contact", group, _eval(er=expert_er))
    return root


def test_load_eval_reads_metrics(tmp_path):
    path = _write(tmp_path, "control", "contact", _eval(er=0.005))
    data = phase_report.load_eval(path)
    assert data["er"] == 0.005
    assert data["positions"] == 100


def test_load_eval_rejects_missing_key(tmp_path):
    path = tmp_path / "eval_contact.json"
    path.write_text(json.dumps({"positions": 10, "top1": 0.5}), encoding="utf-8")
    with pytest.raises(phase_report.PhaseReportError):
        phase_report.load_eval(path)


def test_load_eval_rejects_zero_positions(tmp_path):
    path = _write(tmp_path, "control", "contact", _eval(positions=0))
    with pytest.raises(phase_report.PhaseReportError):
        phase_report.load_eval(path)


def test_collect_groups_by_run(tmp_path):
    _tree(tmp_path)
    collected = phase_report.collect(tmp_path)
    assert set(collected) == {"control", "contact"}
    assert set(collected["control"]) == set(phase_report.GROUPS)


def test_collect_averages_seeds(tmp_path):
    _write(tmp_path, "control", "contact", _eval(er=0.004), seed="seed0")
    _write(tmp_path, "control", "contact", _eval(er=0.006), seed="seed1")
    collected = phase_report.collect(tmp_path)
    entry = collected["control"]["contact"]
    assert entry["er"] == pytest.approx(0.005)
    assert entry["seeds"] == ["seed0", "seed1"]
    assert entry["erStd"] == pytest.approx(0.0014142135, rel=1e-6)


def test_collect_single_seed_has_no_stdev(tmp_path):
    _write(tmp_path, "control", "contact", _eval(er=0.004), seed="seed0")
    collected = phase_report.collect(tmp_path)
    assert collected["control"]["contact"]["erStd"] is None


def test_collect_rejects_missing_directory(tmp_path):
    with pytest.raises(phase_report.PhaseReportError):
        phase_report.collect(tmp_path / "nope")


def test_collect_rejects_empty_directory(tmp_path):
    with pytest.raises(phase_report.PhaseReportError):
        phase_report.collect(tmp_path)


def test_compare_reports_delta_and_ratio(tmp_path):
    _tree(tmp_path, control_er=0.004, expert_er=0.003)
    collected = phase_report.collect(tmp_path)
    rows = phase_report.compare(collected["control"], collected["contact"])
    assert set(rows) == set(phase_report.GROUPS)
    row = rows["contact"]
    assert row["deltaEr"] == pytest.approx(-0.001)
    assert row["erRatio"] == pytest.approx(0.75)
    assert row["expertSeeds"] == ["seed0"]


def test_compare_skips_missing_group(tmp_path):
    _write(tmp_path, "control", "contact", _eval())
    _write(tmp_path, "contact", "contact", _eval())
    collected = phase_report.collect(tmp_path)
    rows = phase_report.compare(collected["control"], collected["contact"])
    assert set(rows) == {"contact"}


def test_verdict_picks_expert_on_clear_gain():
    rows = {"contact": {"erRatio": 0.90}}
    result = phase_report.verdict(rows, min_gain=0.01)
    assert result["decisions"]["contact"] == "uzman"
    assert result["route"] == ["contact"]


def test_verdict_keeps_base_on_noise():
    rows = {"contact": {"erRatio": 0.999}}
    result = phase_report.verdict(rows, min_gain=0.01)
    assert result["decisions"]["contact"] == "taban"
    assert result["route"] == []


def test_verdict_keeps_base_when_worse():
    rows = {"contact": {"erRatio": 1.2}}
    result = phase_report.verdict(rows, min_gain=0.01)
    assert result["decisions"]["contact"] == "taban"


def test_verdict_handles_missing_er():
    rows = {"contact": {"erRatio": None}}
    result = phase_report.verdict(rows)
    assert result["decisions"]["contact"] == "olculemedi"


def test_build_report_merges_experts(tmp_path):
    _tree(tmp_path, control_er=0.004, expert_er=0.003)
    report = phase_report.build_report(tmp_path)
    assert report["control"] == "control"
    assert report["runs"] == ["contact", "control"]
    assert set(report["comparison"]) == set(phase_report.GROUPS)
    assert report["verdict"]["route"] == sorted(phase_report.GROUPS)


def test_build_report_requires_control(tmp_path):
    _write(tmp_path, "contact", "contact", _eval())
    with pytest.raises(phase_report.PhaseReportError):
        phase_report.build_report(tmp_path)


def test_build_report_requires_expert(tmp_path):
    for group in phase_report.GROUPS:
        _write(tmp_path, "control", group, _eval())
    with pytest.raises(phase_report.PhaseReportError):
        phase_report.build_report(tmp_path)


def test_render_markdown_has_row_per_group(tmp_path):
    _tree(tmp_path)
    report = phase_report.build_report(tmp_path)
    text = phase_report.render_markdown(report)
    for group in phase_report.GROUPS:
        assert "| %s |" % (group,) in text
    assert "Yonlendirme:" in text


def test_render_markdown_handles_no_route(tmp_path):
    _tree(tmp_path, control_er=0.004, expert_er=0.004)
    report = phase_report.build_report(tmp_path)
    text = phase_report.render_markdown(report)
    assert "taban ag korunur" in text


def test_main_writes_json_and_markdown(tmp_path):
    _tree(tmp_path)
    json_path = tmp_path / "out.json"
    md_path = tmp_path / "out.md"
    assert (
        phase_report.main(
            [
                "--runs",
                str(tmp_path),
                "--json",
                str(json_path),
                "--md",
                str(md_path),
            ]
        )
        == 0
    )
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["version"] == phase_report.PHASE_REPORT_VERSION
    assert md_path.read_text(encoding="utf-8").startswith("# F8-15")


def test_render_markdown_lists_every_expert_run(tmp_path):
    _tree(tmp_path)
    _write(tmp_path, "raceall", "race", _eval(er=0.0035))
    report = phase_report.build_report(tmp_path)
    text = phase_report.render_markdown(report)
    assert "## Kosu bazinda dokum" in text
    assert "| contact | contact |" in text
    assert "| raceall | race |" in text


def test_render_markdown_omits_breakdown_for_single_expert(tmp_path):
    _tree(tmp_path)
    report = phase_report.build_report(tmp_path)
    text = phase_report.render_markdown(report)
    assert "## Kosu bazinda dokum" not in text
def test_compare_marks_matching_validation_sets(tmp_path):
    _tree(tmp_path, control_er=0.004, expert_er=0.003)
    collected = phase_report.collect(tmp_path)
    rows = phase_report.compare(collected["control"], collected["contact"])
    assert rows["contact"]["comparable"] is True
    assert rows["contact"]["controlPositions"] == rows["contact"]["positions"]


def test_compare_refuses_mismatched_validation_sets(tmp_path):
    for group in phase_report.GROUPS:
        _write(tmp_path, "control", group, _eval(positions=72, er=0.004))
        _write(tmp_path, "contact", group, _eval(positions=1000, er=0.003))
    collected = phase_report.collect(tmp_path)
    rows = phase_report.compare(collected["control"], collected["contact"])
    row = rows["contact"]
    assert row["comparable"] is False
    assert "erRatio" not in row
    assert "72" in row["reason"] and "1000" in row["reason"]
    result = phase_report.verdict(rows, min_gain=0.01)
    assert result["decisions"]["contact"] == "olculemedi"
    assert result["route"] == []
def test_build_report_prefers_comparable_row(tmp_path):
    # "arace" alfabetik olarak "zrace"ten once gelir ve farkli dogrulama
    # kumesiyle olculmustur; baslik tablosu yine de karsilastirilabilir
    # olani gostermelidir.
    for group in phase_report.GROUPS:
        _write(tmp_path, "control", group, _eval(positions=72, er=0.004))
        _write(tmp_path, "arace", group, _eval(positions=1000, er=0.003))
        _write(tmp_path, "zrace", group, _eval(positions=72, er=0.002))
    report = phase_report.build_report(tmp_path)
    assert report["experts"]["arace"]["contact"]["comparable"] is False
    assert report["comparison"]["contact"]["comparable"] is True
    assert report["comparison"]["contact"]["expert"]["er"] == pytest.approx(0.002)
    assert report["verdict"]["decisions"]["contact"] == "uzman"
def test_build_report_prefers_named_expert_over_alphabetical(tmp_path):
    # "control" alfabetik olarak "race"ten once gelir; baslik tablosu yine
    # de adlandirilmis uzmani (race kosusu, race grubu) gostermelidir.
    for group in phase_report.GROUPS:
        _write(tmp_path, "base", group, _eval(positions=1000, er=0.004))
        _write(tmp_path, "control", group, _eval(positions=1000, er=0.0035))
        _write(tmp_path, "race", group, _eval(positions=1000, er=0.003))
    report = phase_report.build_report(tmp_path, control="base")
    assert report["comparison"]["race"]["run"] == "race"
    assert report["comparison"]["race"]["expert"]["er"] == pytest.approx(0.003)
    assert report["comparison"]["contact"]["run"] == "control"
