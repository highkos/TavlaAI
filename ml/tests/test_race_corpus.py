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
    assert str(RC.DEFAULT_OUT).endswith(".json.gz")
    assert RC.DEFAULT_OUT.is_absolute()

# ----------------------------------------------------------------------
# F8-17 -- oyun sonu yarisi (tas toplamis) uretimi
# ----------------------------------------------------------------------


def _endgame_board() -> list[int]:
    """Beyaz 1 tas 21'de (4 pip, 14 toplanmis), Siyah 15 tas 1..6'da."""
    board = [0] * 26
    board[21] = 1
    board[6] = -5
    board[5] = -5
    board[4] = -2
    board[1] = -3
    return board


def test_borne_off_counts_missing_checkers():
    board = _endgame_board()
    assert RC.borne_off(board, 1) == 14
    assert RC.borne_off(board, -1) == 0
    assert RC.borne_off(list(refgen.START_BOARD), 1) == 0
    assert RC.borne_off(list(refgen.START_BOARD), -1) == 0


def test_borne_off_counts_checkers_on_the_bar():
    """F8-19.2: bardaki tas tahtada sayilir, toplanmis degil."""
    board = list(refgen.START_BOARD)
    board[1] -= 1
    board[0] = 1
    assert RC.borne_off(board, 1) == 0
    # Bardaki tas 25 pip ekler; 1 hanesinden dusen tas 24 pip goturur.
    assert RC.pip_count(board, 1) == RC.pip_count(list(refgen.START_BOARD), 1) + 1

    board = list(refgen.START_BOARD)
    board[24] += 1
    board[25] = -1
    assert RC.borne_off(board, -1) == 0
    assert RC.pip_count(board, -1) == RC.pip_count(list(refgen.START_BOARD), -1) + 1


def test_borne_off_matches_checker_total():
    """Tahtadaki + toplanmis tas sayisi her zaman 30."""
    rng = random.Random(41)
    for board, _turn, _dice, _wo, _bo in refgen.random_positions(rng, 200, max_plies=40):
        on_board = sum(abs(int(c)) for c in board)
        assert on_board + RC.borne_off(board, 1) + RC.borne_off(board, -1) == 30


def test_sample_endgame_board_always_bears_off():
    rng = random.Random(101)
    seen = 0
    for _ in range(400):
        board = RC.sample_endgame_board(rng)
        if board is None:
            continue
        seen += 1
        assert RC.is_race_board(board)
        assert RC.borne_off(board, 1) or RC.borne_off(board, -1)
        assert sum(abs(c) for c in board) < 30
    assert seen > 50


def test_sample_endgame_board_respects_pip_bounds():
    rng = random.Random(103)
    for _ in range(400):
        board = RC.sample_endgame_board(rng, min_pips=1, max_pips=20)
        if board is None:
            continue
        assert RC.pip_count(board, 1) <= 20
        assert RC.pip_count(board, -1) <= 20


def test_mirror_board_swaps_colours():
    board = _endgame_board()
    mirrored = RC.mirror_board(board)
    assert RC.pip_count(mirrored, 1) == RC.pip_count(board, -1)
    assert RC.pip_count(mirrored, -1) == RC.pip_count(board, 1)
    assert RC.borne_off(mirrored, 1) == RC.borne_off(board, -1)
    assert RC.borne_off(mirrored, -1) == RC.borne_off(board, 1)
    assert RC.mirror_board(mirrored) == board
    assert RC.is_race_board(mirrored)


def test_sample_endgame_board_is_colour_symmetric():
    """F8-17.5: aynalama olmadan Beyaz sistematik olarak geride kaliyordu."""
    rng = random.Random(211)
    white_ahead = 0
    black_ahead = 0
    for _ in range(3000):
        board = RC.sample_endgame_board(rng)
        if board is None:
            continue
        white_pips = RC.pip_count(board, 1)
        black_pips = RC.pip_count(board, -1)
        if white_pips < black_pips:
            white_ahead += 1
        elif black_pips < white_pips:
            black_ahead += 1
    total = white_ahead + black_ahead
    assert total > 500
    share = white_ahead / total
    assert 0.42 < share < 0.58, share


def test_generate_endgame_share_covers_low_pips():
    positions = RC.generate_race_positions(400, seed=107, endgame_share=0.85)
    mins = [min(p["whitePips"], p["blackPips"]) for p in positions]
    assert min(mins) < RC.MIN_PIPS
    assert sum(1 for m in mins if m < RC.MIN_PIPS) > len(mins) // 3
    assert sum(1 for p in positions if p["whiteOff"] or p["blackOff"]) > 0


def test_generate_without_endgame_share_keeps_thirty_checkers():
    positions = RC.generate_race_positions(200, seed=109)
    for position in positions:
        assert position["whiteOff"] == 0
        assert position["blackOff"] == 0
        assert sum(abs(c) for c in position["board"]) == 30


def test_generate_rejects_bad_endgame_share():
    with pytest.raises(RC.RaceCorpusError):
        RC.generate_race_positions(10, endgame_share=1.5)
    with pytest.raises(RC.RaceCorpusError):
        RC.generate_race_positions(10, endgame_share=-0.1)


def test_check_corpus_accepts_borne_off_positions():
    positions = RC.generate_race_positions(120, seed=113, endgame_share=0.85)
    assert RC.check_corpus({"positions": positions}, min_count=120) == []


def test_check_corpus_flags_off_mismatch():
    positions = RC.generate_race_positions(120, seed=113, endgame_share=0.85)
    index = next(i for i, p in enumerate(positions) if p["whiteOff"])
    positions[index] = dict(positions[index])
    positions[index]["whiteOff"] = 0
    violations = RC.check_corpus({"positions": positions}, min_count=120)
    assert any("tas sayisi" in v for v in violations)
    assert any("whiteOff" in v for v in violations)


def test_build_corpus_records_endgame_share():
    corpus = RC.build_corpus(30, seed=127, label=False, endgame_share=0.5)
    assert corpus["endgameShare"] == 0.5
    assert corpus["endgamePipRange"] == [RC.ENDGAME_MIN_PIPS, RC.ENDGAME_MAX_PIPS]
    assert corpus["pipRange"] == [RC.MIN_PIPS, RC.MAX_PIPS]
    assert RC.check_corpus(corpus, min_count=30) == []

def test_chunks_splits_evenly():
    assert RC._chunks(list(range(10)), 3) == [
        [0, 1, 2, 3],
        [4, 5, 6, 7],
        [8, 9],
    ]
    assert RC._chunks([], 4) == []
    assert RC._chunks([1, 2], 8) == [[1], [2]]


@pytest.mark.slow
def test_build_corpus_parallel_matches_serial():
    serial = RC.build_corpus(4, seed=131, endgame_share=0.85, progress=False, workers=1)
    parallel = RC.build_corpus(
        4, seed=131, endgame_share=0.85, progress=False, workers=2
    )
    assert parallel == serial

def test_build_corpus_skips_label_failures(monkeypatch):
    import opening_corpus

    calls = {"n": 0}
    real = opening_corpus.label_position

    def flaky(referee, position):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("gnubg zaman asimi")
        return real(referee, position)

    monkeypatch.setattr(opening_corpus, "label_position", flaky)
    corpus = RC.build_corpus(3, seed=131, endgame_share=0.85, progress=False, workers=1)
    assert corpus["labelFailures"] == 1
    assert "candidates" not in corpus["positions"][0]
    assert "candidates" in corpus["positions"][1]
    assert RC.check_corpus(corpus, min_count=3) == []


# ----------------------------------------------------------------------
# F8-18 -- tek tarafli oyun sonu (hamle yapan taraf evinde)
# ----------------------------------------------------------------------


def _one_sided_bearoff_board() -> list[int]:
    """Beyaz 21'de (evinde), Siyah 1..12'de (evinde degil)."""
    board = [0] * 26
    board[21] = 1
    board[12] = -3
    board[9] = -4
    board[5] = -5
    board[2] = -3
    return board


def test_bearoff_turn_finds_home_side():
    board = _one_sided_bearoff_board()
    assert RC.bearoff_turn(board) == 1
    assert RC.bearoff_turn(RC.mirror_board(board)) == -1


def test_bearoff_turn_raises_without_home_side():
    with pytest.raises(RC.RaceCorpusError):
        RC.bearoff_turn(list(refgen.START_BOARD))


def test_sample_bearoff_board_mover_is_home():
    rng = random.Random(211)
    seen = 0
    while seen < 300:
        board = RC.sample_bearoff_board(rng)
        if board is None:
            continue
        seen += 1
        turn = RC.bearoff_turn(board)
        assert classify_phase(board, turn) == "bearoff"
        # Rakip bear-off modunda olmamali: saf bearoff dislanir (F7-105).
        assert not refgen.is_bear_off_mode(board, -turn)
        assert RC.is_race_board(board)
        assert sum(abs(int(c)) for c in board) + RC.borne_off(board, 1) + RC.borne_off(
            board, -1
        ) == 30


def test_sample_bearoff_board_respects_pip_gap():
    rng = random.Random(223)
    seen = 0
    while seen < 300:
        board = RC.sample_bearoff_board(rng)
        if board is None:
            continue
        seen += 1
        gap = abs(RC.pip_count(board, 1) - RC.pip_count(board, -1))
        assert gap <= RC.BEAROFF_MAX_PIP_GAP


def test_sample_bearoff_board_is_colour_symmetric():
    rng = random.Random(227)
    white_home = 0
    seen = 0
    while seen < 400:
        board = RC.sample_bearoff_board(rng)
        if board is None:
            continue
        seen += 1
        if RC.bearoff_turn(board) == 1:
            white_home += 1
    assert 0.40 <= white_home / seen <= 0.60


def test_generate_bearoff_share_produces_bearoff_phase():
    positions = RC.generate_race_positions(
        200, seed=229, bearoff_share=1.0, phases=("bearoff",)
    )
    assert {p["phase"] for p in positions} == {"bearoff"}
    ahead = sum(1 for p in positions if p["whitePips"] != p["blackPips"])
    assert ahead > 0
    for position in positions:
        turn = int(position["turn"])
        mine = position["whitePips"] if turn == 1 else position["blackPips"]
        theirs = position["blackPips"] if turn == 1 else position["whitePips"]
        assert abs(mine - theirs) <= RC.BEAROFF_MAX_PIP_GAP


def test_generate_bearoff_share_is_mostly_ahead():
    positions = RC.generate_race_positions(
        400, seed=233, bearoff_share=1.0, phases=("bearoff",)
    )
    ahead = 0
    for position in positions:
        turn = int(position["turn"])
        mine = position["whitePips"] if turn == 1 else position["blackPips"]
        theirs = position["blackPips"] if turn == 1 else position["whitePips"]
        if mine < theirs:
            ahead += 1
    assert ahead / len(positions) >= 0.60


def test_generate_rejects_bad_bearoff_share():
    with pytest.raises(RC.RaceCorpusError):
        RC.generate_race_positions(10, bearoff_share=1.5)
    with pytest.raises(RC.RaceCorpusError):
        RC.generate_race_positions(10, endgame_share=0.6, bearoff_share=0.6)


def test_check_corpus_accepts_bearoff_phase():
    corpus = RC.build_corpus(
        40, seed=239, label=False, bearoff_share=1.0, phases=("bearoff",)
    )
    assert corpus["phases"] == ["bearoff"]
    assert RC.check_corpus(corpus, min_count=40) == []


def test_check_corpus_flags_unexpected_phase():
    corpus = RC.build_corpus(
        20, seed=241, label=False, bearoff_share=1.0, phases=("bearoff",)
    )
    corpus["phases"] = ["race"]
    violations = RC.check_corpus(corpus, min_count=20)
    assert any("faz" in v for v in violations)


def test_build_corpus_records_bearoff_share():
    corpus = RC.build_corpus(
        30, seed=251, label=False, bearoff_share=1.0, phases=("bearoff",)
    )
    assert corpus["bearoffShare"] == 1.0
    assert corpus["bearoffMaxPipGap"] == RC.BEAROFF_MAX_PIP_GAP
    assert corpus["endgameShare"] == 0.0
    assert corpus["version"] == RC.RACE_CORPUS_VERSION
