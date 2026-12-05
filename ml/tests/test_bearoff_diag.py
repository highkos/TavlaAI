"""F8-19 -- bearoff teshis kumesi testleri."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import bearoff_diag as BD


def test_build_cases_count_and_phase():
    cases = BD.build_cases(6, seed=19)
    assert len(cases) == 6
    assert all(case["phase"] == "bearoff" for case in cases)


def test_build_cases_have_enough_afterstates():
    cases = BD.build_cases(6, seed=19)
    assert all(len(case["afterStates"]) >= BD.MIN_AFTERSTATES for case in cases)


def test_build_cases_boards_are_unique():
    cases = BD.build_cases(8, seed=19)
    boards = {tuple(case["board"]) for case in cases}
    assert len(boards) == len(cases)


def test_build_cases_names_are_unique():
    cases = BD.build_cases(8, seed=19)
    names = {case["name"] for case in cases}
    assert len(names) == len(cases)


def test_build_cases_is_deterministic():
    first = BD.build_cases(5, seed=19)
    second = BD.build_cases(5, seed=19)
    assert [case["board"] for case in first] == [case["board"] for case in second]


def test_build_cases_seed_changes_sample():
    first = BD.build_cases(5, seed=19)
    second = BD.build_cases(5, seed=20)
    assert [case["board"] for case in first] != [case["board"] for case in second]


def test_build_cases_rejects_nonpositive_count():
    with pytest.raises(BD.BearoffDiagError):
        BD.build_cases(0)


def test_build_cases_covers_both_turns():
    cases = BD.build_cases(20, seed=19)
    assert {case["turn"] for case in cases} == {1, -1}


def test_build_corpus_shape():
    corpus = BD.build_corpus(6, seed=19)
    assert corpus["corpusVersion"] == BD.BEAROFF_DIAG_VERSION
    assert corpus["generator"] == "ml/bearoff_diag.py"
    assert corpus["seed"] == 19
    assert corpus["phaseCounts"] == {"bearoff": 6}
    assert corpus["headlinePhases"] == ["bearoff"]
    assert len(corpus["cases"]) == 6


def test_build_corpus_splits_cover_all_cases():
    corpus = BD.build_corpus(6, seed=19)
    names = [case["name"] for case in corpus["cases"]]
    assert corpus["splits"]["test"] == names


def test_write_read_corpus_roundtrip(tmp_path: Path):
    corpus = BD.build_corpus(4, seed=19)
    path = tmp_path / "ref.json"
    BD.write_corpus(path, corpus)
    loaded = BD.read_corpus(path)
    assert loaded["cases"] == corpus["cases"]
    assert loaded["phaseCounts"] == corpus["phaseCounts"]


def test_write_corpus_uses_lf(tmp_path: Path):
    corpus = BD.build_corpus(3, seed=19)
    path = tmp_path / "ref.json"
    BD.write_corpus(path, corpus)
    raw = path.read_bytes()
    assert b"\r\n" not in raw
    assert raw.endswith(b"\n")


def test_read_corpus_missing_raises(tmp_path: Path):
    with pytest.raises(BD.BearoffDiagError):
        BD.read_corpus(tmp_path / "nope.json")


def test_read_corpus_empty_raises(tmp_path: Path):
    path = tmp_path / "empty.json"
    path.write_text(json.dumps({"cases": []}), encoding="utf-8")
    with pytest.raises(BD.BearoffDiagError):
        BD.read_corpus(path)


def test_cli_build_writes_corpus(tmp_path: Path):
    out = tmp_path / "ref.json"
    code = BD.main(["build", "--count", "4", "--seed", "19", "--out", str(out), "--quiet"])
    assert code == 0
    corpus = BD.read_corpus(out)
    assert len(corpus["cases"]) == 4


def test_cli_measure_requires_arm(tmp_path: Path):
    corpus = BD.build_corpus(3, seed=19)
    path = tmp_path / "ref.json"
    BD.write_corpus(path, corpus)
    with pytest.raises(BD.BearoffDiagError):
        BD.main(["measure", "--corpus", str(path), "--out", str(tmp_path / "o.json"), "--quiet"])


def test_cli_measure_rejects_bad_arm_spec(tmp_path: Path):
    corpus = BD.build_corpus(3, seed=19)
    path = tmp_path / "ref.json"
    BD.write_corpus(path, corpus)
    with pytest.raises(BD.BearoffDiagError):
        BD.main(
            [
                "measure",
                "--corpus",
                str(path),
                "--arm",
                "noequals",
                "--out",
                str(tmp_path / "o.json"),
                "--quiet",
            ]
        )
