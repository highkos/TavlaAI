"""F8-23 Kol A pozisyon listesi ureticisinin testleri."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import f823_positions as pos


# --- generate --------------------------------------------------------------


def test_generate_shape():
    rows = pos.generate(4, seed=11, max_plies=6)
    assert len(rows) == 4
    for row in rows:
        assert len(row) == 5
        board, turn, dice, white_off, black_off = row
        assert len(board) == 26
        assert all(isinstance(v, int) for v in board)
        assert turn in (-1, 1)
        assert sum(abs(v) for v in board) == 30
        assert len(dice) == 2
        assert all(1 <= d <= 6 for d in dice)
        assert isinstance(white_off, int) and isinstance(black_off, int)


def test_generate_is_deterministic():
    first = pos.generate(6, seed=99, max_plies=6)
    second = pos.generate(6, seed=99, max_plies=6)
    assert first == second


def test_generate_seed_changes_list():
    first = pos.generate(20, seed=1, max_plies=6)
    second = pos.generate(20, seed=2, max_plies=6)
    assert first != second


def test_generate_rejects_non_positive_count():
    with pytest.raises(pos.PositionsError):
        pos.generate(0)


def test_generate_rejects_negative_count():
    with pytest.raises(pos.PositionsError):
        pos.generate(-3)


# --- self_check ------------------------------------------------------------


def test_self_check_reports_deterministic():
    report = pos.self_check(3, seed=5, max_plies=6)
    assert report["deterministic"] is True
    assert report["count"] == 3
    assert report["seed"] == 5
    assert report["maxPlies"] == 6


def test_self_check_detects_non_determinism(monkeypatch):
    calls = {"n": 0}

    def fake_generate(count, *, seed=0, max_plies=0):
        calls["n"] += 1
        return [[[calls["n"]] * 26, 0, [1, 2], 0, 0]]

    monkeypatch.setattr(pos, "generate", fake_generate)
    with pytest.raises(pos.PositionsError):
        pos.self_check(1)


def test_self_check_detects_count_mismatch(monkeypatch):
    monkeypatch.setattr(pos, "generate", lambda count, **kw: [])
    with pytest.raises(pos.PositionsError):
        pos.self_check(2)


# --- CLI -------------------------------------------------------------------


def test_parser_defaults():
    args = pos.build_parser().parse_args(["--out", "x.json"])
    assert args.count == pos.DEFAULT_COUNT
    assert args.seed == pos.DEFAULT_SEED
    assert args.max_plies == pos.DEFAULT_MAX_PLIES
    assert args.no_check is False


def test_main_writes_positions(tmp_path: Path, capsys):
    out = tmp_path / "positions.json"
    code = pos.main(["--out", str(out), "--count", "3", "--seed", "7", "--max-plies", "6", "--no-check"])
    assert code == 0
    rows = json.loads(out.read_text(encoding="utf-8"))
    assert len(rows) == 3
    report = json.loads(capsys.readouterr().out)
    assert report["count"] == 3
    assert "selfCheck" not in report


def test_main_runs_self_check_by_default(tmp_path: Path, capsys):
    out = tmp_path / "positions.json"
    code = pos.main(["--out", str(out), "--count", "2", "--seed", "7", "--max-plies", "6"])
    assert code == 0
    report = json.loads(capsys.readouterr().out)
    assert report["selfCheck"]["deterministic"] is True


def test_main_creates_parent_directory(tmp_path: Path):
    out = tmp_path / "nested" / "deep" / "positions.json"
    pos.main(["--out", str(out), "--count", "2", "--seed", "7", "--max-plies", "6", "--no-check"])
    assert out.exists()


def test_module_is_ascii():
    text = Path(pos.__file__).read_text(encoding="utf-8")
    assert text.encode("ascii")
