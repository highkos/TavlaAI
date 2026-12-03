"""F8-15 -- yaris korpusu testleri."""

from __future__ import annotations

import random

import pytest

import gnubg_er
import race_corpus as RC
from er_harness import classify_phase
from tools import reference_gen as refgen


def test_pip_count_matches_gnubg_er():
    rng = random.Random(11)
    for _ in range(40):
        board = list(refgen.START_BOARD)
        white_off = black_off = 0
        turn = 1
        for _ in range(rng.randint(0, 40)):
            d1, d2 = rng.randint(1, 6), rng.randint(1, 6)
            dice = [d1] * 4 if d1 == d2 else [d1, d2]
            _, states = refgen.legal_after_states(board, turn, dice, white_off, black_off)
            if not states:
                break
            board, white_off, black_off = rng.choice(sorted(states))
            turn = -turn
        if white_off >= 15 or black_off >= 15:
            continue
        assert RC.pip_count(board, 1) == gnubg_er.pip_count(board, 1)
        assert RC.pip_count(board, -1) == gnubg_er.pip_count(board, -1)


def test_start_board_is_not_a_race():
    assert not RC.is_race_board(refgen.START_BOARD)


def test_bar_position_is_not_a_race():
    board = list(refgen.START_BOARD)
    board[0] = 1
    board[6] = 0
    assert not RC.is_race_board(board)


def test_hand_built_race_is_recognised():
    board = [0] * 26
    for point in range(19, 25):
        board[point] = 3
    board[19] = 0
    board[20] = 3
    board[21] = 3
    board[22] = 3
    board[23] = 3
    board[24] = 3
    for point in range(1, 6):
        board[point] = -3
    assert sum(abs(c) for c in board) == 30
    assert RC.is_race_board(board)


def test_is_race_board_agrees_with_classify_phase():
    for position in RC.generate_race_positions(200, seed=3):
        assert RC.is_race_board(position["board"])
        assert classify_phase(position["board"], position["turn"]) == "race"


def test_generate_is_deterministic():
    first = RC.generate_race_positions(50, seed=5)
    second = RC.generate_race_positions(50, seed=5)
    assert [p["board"] for p in first] == [p["board"] for p in second]


def test_generate_produces_unique_boards():
    positions = RC.generate_race_positions(300, seed=9)
    keys = {tuple(p["board"]) for p in positions}
    assert len(keys) == len(positions)


def test_generate_respects_pip_bounds():
    for position in RC.generate_race_positions(200, seed=13):
        assert RC.MIN_PIPS <= position["whitePips"] <= RC.MAX_PIPS
        assert RC.MIN_PIPS <= position["blackPips"] <= RC.MAX_PIPS


def test_generate_keeps_thirty_checkers():
    for position in RC.generate_race_positions(200, seed=17):
        assert sum(abs(c) for c in position["board"]) == 30


def test_generate_has_no_bar_checkers():
    for position in RC.generate_race_positions(200, seed=19):
        assert position["board"][0] == 0
        assert position["board"][25] == 0


def test_generate_covers_both_turns():
    positions = RC.generate_race_positions(200, seed=23)
    turns = {p["turn"] for p in positions}
    assert turns == {1, -1}


def test_generate_rejects_non_positive_count():
    with pytest.raises(RC.RaceCorpusError):
        RC.generate_race_positions(0)


def test_generate_rejects_empty_phases():
    with pytest.raises(RC.RaceCorpusError):
        RC.generate_race_positions(10, phases=())


def test_generate_can_include_bearoff():
    positions = RC.generate_race_positions(400, seed=29, phases=("race", "bearoff"))
    phases = {p["phase"] for p in positions}
    assert "race" in phases
    assert phases <= {"race", "bearoff"}


def test_generate_raises_when_attempts_exhausted():
    with pytest.raises(RC.RaceCorpusError):
        RC.generate_race_positions(1000, seed=31, max_attempts=5)


def test_check_corpus_accepts_generated_corpus():
    positions = RC.generate_race_positions(100, seed=37)
    assert RC.check_corpus({"positions": positions}, min_count=100) == []


def test_check_corpus_flags_non_race_board():
    positions = RC.generate_race_positions(5, seed=41)
    positions[0] = dict(positions[0])
    positions[0]["board"] = list(refgen.START_BOARD)
    violations = RC.check_corpus({"positions": positions}, min_count=5)
    assert any("yaris degil" in v for v in violations)


def test_check_corpus_flags_duplicate_board():
    positions = RC.generate_race_positions(5, seed=43)
    positions[1] = dict(positions[0])
    violations = RC.check_corpus({"positions": positions}, min_count=5)
    assert any("yinelenen" in v for v in violations)


def test_check_corpus_flags_pip_mismatch():
    positions = RC.generate_race_positions(5, seed=47)
    positions[0] = dict(positions[0])
    positions[0]["whitePips"] = 1
    violations = RC.check_corpus({"positions": positions}, min_count=5)
    assert any("whitePips" in v for v in violations)


def test_check_corpus_flags_short_corpus():
    violations = RC.check_corpus({"positions": []}, min_count=10)
    assert any("pozisyon" in v for v in violations)


def test_build_corpus_without_labels():
    corpus = RC.build_corpus(20, seed=53, label=False)
    assert corpus["version"] == RC.RACE_CORPUS_VERSION
    assert corpus["kind"] == "race"
    assert corpus["plies"] == 0
    assert len(corpus["positions"]) == 20
    assert "labels" not in corpus["positions"][0]
def test_write_and_read_corpus_roundtrip_plain(tmp_path):
    corpus = RC.build_corpus(6, seed=61, label=False)
    path = tmp_path / "corpus.json"
    RC.write_corpus(path, corpus)
    assert RC.read_corpus(path) == corpus


def test_write_and_read_corpus_roundtrip_gzip(tmp_path):
    corpus = RC.build_corpus(6, seed=61, label=False)
    path = tmp_path / "corpus.json.gz"
    RC.write_corpus(path, corpus)
    assert path.read_bytes()[:2] == b"\x1f\x8b"
    assert RC.read_corpus(path) == corpus


def test_default_out_is_gzipped():
    assert RC.DEFAULT_OUT.endswith(".json.gz")
