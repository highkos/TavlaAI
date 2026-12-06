"""F8-23 ppg karsilastirma modulunun testleri."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import f823_ppg_compare as cmp


def _write_checkpoint(path: Path, pairs) -> Path:
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for index, scores in enumerate(pairs):
            handle.write(
                json.dumps(
                    {
                        "key": {"checkpointVersion": 1, "path": "search1"},
                        "pair": index,
                        "scores": list(scores),
                        "plies": [50, 50],
                        "finished": [True, True],
                    }
                )
                + "\n"
            )
    return path


# --- load_pairs ------------------------------------------------------------


def test_load_pairs_reads_scores(tmp_path: Path):
    path = _write_checkpoint(tmp_path / "a.jsonl", [[1.0, -1.0], [2.0, 0.0]])
    pairs = cmp.load_pairs(path)
    assert pairs == {0: [1.0, -1.0], 1: [2.0, 0.0]}


def test_load_pairs_skips_truncated_last_line(tmp_path: Path):
    path = _write_checkpoint(tmp_path / "a.jsonl", [[1.0, -1.0]])
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write('{"pair": 1, "scores": [1.0')
    assert cmp.load_pairs(path) == {0: [1.0, -1.0]}


def test_load_pairs_rejects_missing_file(tmp_path: Path):
    with pytest.raises(cmp.CompareError):
        cmp.load_pairs(tmp_path / "nope.jsonl")


def test_load_pairs_rejects_empty_file(tmp_path: Path):
    path = tmp_path / "empty.jsonl"
    path.write_text("", encoding="utf-8")
    with pytest.raises(cmp.CompareError):
        cmp.load_pairs(path)


# --- arm_summary -----------------------------------------------------------


def test_arm_summary_counts_games_and_pairs():
    pairs = {0: [1.0, -1.0], 1: [1.0, 1.0]}
    summary = cmp.arm_summary(pairs, resamples=200, seed=0)
    assert summary["pairs"] == 2
    assert summary["games"] == 4
    assert summary["ppg"] == pytest.approx(0.5)
    assert summary["winRate"] == pytest.approx(0.75)


def test_arm_summary_ci_brackets_mean():
    pairs = {i: [1.0, -1.0] for i in range(20)}
    summary = cmp.arm_summary(pairs, resamples=500, seed=0)
    assert summary["ppgCiLow"] <= summary["ppg"] <= summary["ppgCiHigh"]


def test_arm_summary_std_error_shrinks_with_games():
    small = cmp.arm_summary({i: [1.0, -1.0] for i in range(10)}, resamples=200, seed=0)
    large = cmp.arm_summary({i: [1.0, -1.0] for i in range(40)}, resamples=200, seed=0)
    assert large["ppgStdError"] < small["ppgStdError"]


# --- paired_compare --------------------------------------------------------


def test_paired_compare_uses_common_pairs_only():
    control = {0: [1.0, 1.0], 1: [1.0, 1.0], 2: [1.0, 1.0]}
    treatment = {0: [1.0, 1.0], 1: [1.0, 1.0]}
    result = cmp.paired_compare(control, treatment, resamples=200, seed=0)
    assert result["pairs"] == 2
    assert result["games"] == 4


def test_paired_compare_detects_identical_arms():
    control = {i: [1.0, -1.0] for i in range(10)}
    treatment = {i: [1.0, -1.0] for i in range(10)}
    result = cmp.paired_compare(control, treatment, resamples=200, seed=0)
    assert result["diffMean"] == pytest.approx(0.0)
    assert result["identicalPairs"] == 10
    assert result["identicalRate"] == pytest.approx(1.0)
    assert result["significant"] is False


def test_paired_compare_detects_consistent_gain():
    control = {i: [-1.0, -1.0] for i in range(30)}
    treatment = {i: [1.0, 1.0] for i in range(30)}
    result = cmp.paired_compare(control, treatment, resamples=500, seed=0)
    assert result["diffMean"] == pytest.approx(4.0)
    assert result["significant"] is True
    assert result["diffCiLow"] > 0.0


def test_paired_compare_detects_consistent_loss():
    control = {i: [1.0, 1.0] for i in range(30)}
    treatment = {i: [-1.0, -1.0] for i in range(30)}
    result = cmp.paired_compare(control, treatment, resamples=500, seed=0)
    assert result["diffMean"] == pytest.approx(-4.0)
    assert result["significant"] is True
    assert result["diffCiHigh"] < 0.0


def test_paired_compare_rejects_too_few_common_pairs():
    with pytest.raises(cmp.CompareError):
        cmp.paired_compare({0: [1.0, 1.0]}, {0: [1.0, 1.0]}, resamples=100, seed=0)


def test_paired_compare_reports_alpha_and_resamples():
    control = {i: [1.0, -1.0] for i in range(5)}
    treatment = {i: [1.0, -1.0] for i in range(5)}
    result = cmp.paired_compare(control, treatment, resamples=123, seed=0)
    assert result["resamples"] == 123
    assert result["alpha"] == pytest.approx(0.05)


# --- build_report ----------------------------------------------------------


def test_build_report_has_all_sections(tmp_path: Path):
    control = _write_checkpoint(tmp_path / "c.jsonl", [[1.0, -1.0]] * 5)
    treatment = _write_checkpoint(tmp_path / "t.jsonl", [[1.0, 1.0]] * 5)
    report = cmp.build_report(control, treatment, resamples=200, seed=0)
    assert set(report) == {"reportVersion", "control", "treatment", "paired"}
    assert report["reportVersion"] == cmp.REPORT_VERSION
    assert report["control"]["pairs"] == 5
    assert report["treatment"]["ppg"] == pytest.approx(1.0)


# --- render_markdown -------------------------------------------------------


def test_render_markdown_mentions_both_arms(tmp_path: Path):
    control = _write_checkpoint(tmp_path / "c.jsonl", [[1.0, -1.0]] * 5)
    treatment = _write_checkpoint(tmp_path / "t.jsonl", [[1.0, 1.0]] * 5)
    text = cmp.render_markdown(cmp.build_report(control, treatment, resamples=200, seed=0))
    assert "control" in text
    assert "treatment" in text
    assert "Eslesmis fark" in text


def test_render_markdown_states_not_significant(tmp_path: Path):
    control = _write_checkpoint(tmp_path / "c.jsonl", [[1.0, -1.0]] * 5)
    treatment = _write_checkpoint(tmp_path / "t.jsonl", [[1.0, -1.0]] * 5)
    text = cmp.render_markdown(cmp.build_report(control, treatment, resamples=200, seed=0))
    assert "anlamli degil" in text


def test_render_markdown_states_direction_when_significant(tmp_path: Path):
    control = _write_checkpoint(tmp_path / "c.jsonl", [[-1.0, -1.0]] * 30)
    treatment = _write_checkpoint(tmp_path / "t.jsonl", [[1.0, 1.0]] * 30)
    text = cmp.render_markdown(cmp.build_report(control, treatment, resamples=500, seed=0))
    assert "tedavi lehine" in text


def test_render_markdown_is_ascii(tmp_path: Path):
    control = _write_checkpoint(tmp_path / "c.jsonl", [[1.0, -1.0]] * 5)
    treatment = _write_checkpoint(tmp_path / "t.jsonl", [[1.0, 1.0]] * 5)
    text = cmp.render_markdown(cmp.build_report(control, treatment, resamples=200, seed=0))
    text.encode("ascii")


# --- main ------------------------------------------------------------------


def test_main_writes_json_and_markdown(tmp_path: Path):
    control = _write_checkpoint(tmp_path / "c.jsonl", [[1.0, -1.0]] * 5)
    treatment = _write_checkpoint(tmp_path / "t.jsonl", [[1.0, 1.0]] * 5)
    out = tmp_path / "out.json"
    md = tmp_path / "out.md"
    code = cmp.main(
        [
            "--control", str(control),
            "--treatment", str(treatment),
            "--out", str(out),
            "--md", str(md),
            "--resamples", "200",
        ]
    )
    assert code == 0
    assert json.loads(out.read_text(encoding="utf-8"))["paired"]["pairs"] == 5
    assert "Eslesmis fark" in md.read_text(encoding="utf-8")
