"""F8-19 -- faz dengeli taban korpus testleri."""

from __future__ import annotations

import json
import random

import pytest

import phase_corpus as PC
import race_corpus as RC
import tools.reference_gen as refgen
from er_harness import classify_phase


def test_default_target_shares_sum_to_one():
    total = sum(PC.DEFAULT_TARGET_SHARES.values())
    assert abs(total - 1.0) < 1e-9


def test_default_target_shares_cover_known_phases():
    assert set(PC.DEFAULT_TARGET_SHARES) <= set(PC.PHASES)
    # ``closed`` gercek oyunda <= %0,3 ve rastgele oyun onu uretmiyor.
    assert PC.DEFAULT_TARGET_SHARES["closed"] == 0.0


def test_real_phase_shares_are_measured_values():
    assert abs(sum(PC.REAL_PHASE_SHARES.values()) - 1.0) < 1e-9
    assert PC.REAL_PHASE_SHARES["contact"] > PC.REAL_PHASE_SHARES["bar"]
    assert PC.REAL_PHASE_SHARES["bearoff"] > PC.REAL_PHASE_SHARES["race"]


def test_normalize_shares_rejects_unknown_phase():
    with pytest.raises(PC.PhaseCorpusError):
        PC.normalize_shares({"contact": 1.0, "nonsense": 0.5})


def test_normalize_shares_rejects_negative():
    with pytest.raises(PC.PhaseCorpusError):
        PC.normalize_shares({"contact": -0.1, "bar": 1.1})


def test_normalize_shares_rejects_empty():
    with pytest.raises(PC.PhaseCorpusError):
        PC.normalize_shares({})


def test_normalize_shares_rescales():
    out = PC.normalize_shares({"contact": 2.0, "bar": 2.0})
    assert out == {"contact": 0.5, "bar": 0.5}


def test_quotas_sum_to_count():
    for count in (1, 7, 100, 1001):
        out = PC.quotas(count, PC.DEFAULT_TARGET_SHARES)
        assert sum(out.values()) == count
        assert set(out) == set(PC.DEFAULT_TARGET_SHARES)


def test_quotas_respect_ordering():
    out = PC.quotas(1000, PC.DEFAULT_TARGET_SHARES)
    assert out["contact"] > out["bar"] > out["bearoff"] > out["race"]


def test_two_sided_bearoff_is_bear_off_for_both_sides():
    rng = random.Random(7)
    seen = 0
    for _ in range(400):
        board = PC.sample_two_sided_bearoff_board(rng)
        if board is None:
            continue
        seen += 1
        assert refgen.is_bear_off_mode(board, 1)
        assert refgen.is_bear_off_mode(board, -1)
        assert classify_phase(board, 1) == "bearoff"
        assert classify_phase(board, -1) == "bearoff"
    assert seen > 50


def test_two_sided_bearoff_keeps_checkers_on_board():
    rng = random.Random(11)
    for _ in range(400):
        board = PC.sample_two_sided_bearoff_board(rng)
        if board is None:
            continue
        assert RC.borne_off(board, 1) <= 14
        assert RC.borne_off(board, -1) <= 14
        assert sum(abs(int(c)) for c in board) >= 2


def test_two_sided_bearoff_respects_pip_gap():
    rng = random.Random(13)
    for _ in range(400):
        board = PC.sample_two_sided_bearoff_board(rng, max_pip_gap=10)
        if board is None:
            continue
        gap = abs(RC.pip_count(board, 1) - RC.pip_count(board, -1))
        assert gap <= 10


def test_two_sided_bearoff_is_colour_symmetric():
    rng = random.Random(17)
    white_ahead = 0
    black_ahead = 0
    for _ in range(600):
        board = PC.sample_two_sided_bearoff_board(rng)
        if board is None:
            continue
        if RC.pip_count(board, 1) < RC.pip_count(board, -1):
            white_ahead += 1
        elif RC.pip_count(board, -1) < RC.pip_count(board, 1):
            black_ahead += 1
    assert white_ahead and black_ahead
    assert abs(white_ahead - black_ahead) < 0.35 * (white_ahead + black_ahead)


def test_generate_phase_positions_hits_target_shares():
    positions = PC.generate_phase_positions(400, seed=5)
    assert len(positions) == 400
    shares = PC.phase_shares(positions)
    for phase, want in PC.DEFAULT_TARGET_SHARES.items():
        assert abs(shares[phase] - want) <= 0.01, (phase, shares[phase], want)


def test_generate_phase_positions_phases_match_classifier():
    positions = PC.generate_phase_positions(300, seed=9)
    for position in positions:
        assert position["phase"] == classify_phase(position["board"], position["turn"])


def test_generate_phase_positions_is_deterministic():
    first = PC.generate_phase_positions(200, seed=21)
    second = PC.generate_phase_positions(200, seed=21)
    assert [p["board"] for p in first] == [p["board"] for p in second]
    assert [p["dice"] for p in first] == [p["dice"] for p in second]


def test_generate_phase_positions_has_no_duplicate_boards():
    positions = PC.generate_phase_positions(300, seed=23)
    boards = [tuple(p["board"]) for p in positions]
    assert len(set(boards)) == len(boards)


def test_generate_phase_positions_dice_are_canonical():
    positions = PC.generate_phase_positions(200, seed=25)
    for position in positions:
        dice = position["dice"]
        assert len(dice) in (2, 4)
        if len(dice) == 4:
            assert len(set(dice)) == 1
        else:
            assert dice == sorted(dice)


def test_generate_phase_positions_rejects_bad_count():
    with pytest.raises(PC.PhaseCorpusError):
        PC.generate_phase_positions(0)


def test_build_phase_corpus_records_shares():
    corpus = PC.build_phase_corpus(200, seed=27)
    assert corpus["version"] == PC.PHASE_CORPUS_VERSION
    assert corpus["kind"] == "phase"
    assert len(corpus["positions"]) == 200
    assert abs(sum(corpus["actualShares"].values()) - 1.0) < 1e-9
    assert sum(corpus["histogram"].values()) == 200


def test_check_phase_corpus_accepts_generated():
    corpus = PC.build_phase_corpus(200, seed=29)
    assert PC.check_phase_corpus(corpus, min_count=200) == []


def test_check_phase_corpus_flags_share_drift():
    corpus = PC.build_phase_corpus(200, seed=31)
    corpus["targetShares"] = {"contact": 0.9, "bar": 0.1}
    violations = PC.check_phase_corpus(corpus)
    assert any("payi" in v for v in violations)


def test_check_phase_corpus_flags_duplicate_board():
    corpus = PC.build_phase_corpus(100, seed=33)
    corpus["positions"][1]["board"] = list(corpus["positions"][0]["board"])
    violations = PC.check_phase_corpus(corpus)
    assert any("yinelenen" in v for v in violations)


def test_positions_file_roundtrip(tmp_path):
    positions = PC.generate_phase_positions(120, seed=35)
    path = tmp_path / "positions.json"
    PC.write_positions_file(path, positions)
    back = PC.read_positions_file(path)
    assert len(back) == len(positions)
    for original, restored in zip(positions, back):
        board, turn, dice, white_off, black_off = restored
        assert board == original["board"]
        assert turn == original["turn"]
        assert dice == original["dice"]
        assert white_off == original["whiteOff"]
        assert black_off == original["blackOff"]


def test_positions_file_rejects_short_entry(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps([[list(refgen.START_BOARD), 1, [3, 4]]]), encoding="utf-8")
    with pytest.raises(PC.PhaseCorpusError):
        PC.read_positions_file(path)


def test_positions_file_is_plain_json(tmp_path):
    positions = PC.generate_phase_positions(60, seed=37)
    path = tmp_path / "positions.json"
    PC.write_positions_file(path, positions)
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(raw, list)
    assert len(raw[0]) == 5
    assert len(raw[0][0]) == 26


# ----------------------------------------------------------------------
# F8-19.11 -- etiket yeniden kullanimi
# ----------------------------------------------------------------------


def _synthetic_dataset(positions):
    """Her pozisyon icin tek adayli bir ``PolicyDataset`` kurar."""
    import gnubg_distill as gd
    import gnubg_er
    import numpy as np

    # Gercek etiketleme yolu da vektoru **hamle yapanin** perspektifiyle
    # uretir (``gnubg_distill`` satir 206); faz siniflandirici buna dayanir.
    rows = [
        gnubg_er.vectorize(
            pos["board"],
            pos["whiteOff"],
            pos["blackOff"],
            perspective=int(pos["turn"]),
        )
        for pos in positions
    ]
    x = np.asarray(rows, dtype=np.float32)
    n = len(positions)
    return gd.PolicyDataset(
        x=x,
        offsets=np.arange(n + 1, dtype=np.int64),
        best=np.zeros(n, dtype=np.int64),
        y=np.zeros(n, dtype=np.float32),
        meta={},
    )


def test_position_phases_matches_classify_phase():
    positions = PC.generate_phase_positions(120, seed=41)
    dataset = _synthetic_dataset(positions)
    phases = PC.position_phases(dataset)
    assert len(phases) == len(positions)
    for pos, phase in zip(positions, phases):
        assert phase == classify_phase(pos["board"], pos["turn"])


def test_plan_reuse_reuse_plus_new_equals_quota():
    positions = PC.generate_phase_positions(200, seed=43)
    dataset = _synthetic_dataset(positions)
    plan = PC.plan_reuse(dataset, count=200, seed=19)
    for phase in PC.PHASES:
        assert plan["reuse"][phase] + plan["new"][phase] == plan["quotas"].get(phase, 0)


def test_plan_reuse_never_reuses_more_than_available():
    positions = PC.generate_phase_positions(200, seed=45)
    dataset = _synthetic_dataset(positions)
    plan = PC.plan_reuse(dataset, count=200, seed=19)
    for phase in PC.PHASES:
        assert plan["reuse"][phase] <= plan["available"][phase]


def test_plan_reuse_indices_are_unique_and_in_range():
    positions = PC.generate_phase_positions(200, seed=47)
    dataset = _synthetic_dataset(positions)
    plan = PC.plan_reuse(dataset, count=200, seed=19)
    seen = []
    for phase in PC.PHASES:
        seen.extend(plan["reuseIndices"][phase])
    assert len(seen) == len(set(seen))
    assert all(0 <= i < len(dataset) for i in seen)


def test_plan_reuse_is_deterministic():
    positions = PC.generate_phase_positions(200, seed=49)
    dataset = _synthetic_dataset(positions)
    first = PC.plan_reuse(dataset, count=200, seed=19)
    second = PC.plan_reuse(dataset, count=200, seed=19)
    assert first["reuseIndices"] == second["reuseIndices"]


def test_plan_reuse_subsamples_when_stock_exceeds_quota():
    positions = PC.generate_phase_positions(300, seed=51)
    dataset = _synthetic_dataset(positions)
    plan = PC.plan_reuse(dataset, count=60, seed=19)
    for phase in PC.PHASES:
        assert plan["new"][phase] == 0
        assert plan["reuse"][phase] == plan["quotas"].get(phase, 0)


def test_plan_reuse_keep_all_never_cuts_stock():
    """F8-20: ``keep_all`` stogu kesmez, kota yalnizca alt sinirdir."""
    positions = PC.generate_phase_positions(300, seed=51)
    dataset = _synthetic_dataset(positions)
    plan = PC.plan_reuse(dataset, count=60, seed=19, keep_all=True)
    assert plan["keepAll"] is True
    for phase in PC.PHASES:
        assert plan["reuse"][phase] == plan["available"][phase]
        assert plan["new"][phase] == max(0, plan["quotas"].get(phase, 0) - plan["available"][phase])


def test_plan_reuse_keep_all_keeps_every_index():
    positions = PC.generate_phase_positions(300, seed=55)
    dataset = _synthetic_dataset(positions)
    plan = PC.plan_reuse(dataset, count=60, seed=19, keep_all=True)
    seen = []
    for phase in PC.PHASES:
        seen.extend(plan["reuseIndices"][phase])
    assert sorted(seen) == list(range(len(dataset)))


def test_plan_reuse_keep_all_equals_default_when_stock_is_short():
    """Stok her fazda kotanin altindaysa iki mod ayni plani vermeli."""
    positions = PC.generate_phase_positions(120, seed=57)
    dataset = _synthetic_dataset(positions)
    plain = PC.plan_reuse(dataset, count=400, seed=19)
    kept = PC.plan_reuse(dataset, count=400, seed=19, keep_all=True)
    assert plain["reuse"] == kept["reuse"]
    assert plain["new"] == kept["new"]


def test_generate_missing_positions_matches_plan():
    plan = {
        "new": {"contact": 40, "bar": 0, "bearoff": 20, "race": 10, "closed": 0}
    }
    positions = PC.generate_missing_positions(plan, seed=53, pool_factor=8.0)
    assert len(positions) == 70
    histogram = PC.phase_histogram(positions)
    assert histogram["contact"] == 40
    assert histogram["bearoff"] == 20
    assert histogram["race"] == 10
    assert histogram["bar"] == 0


def test_generate_missing_positions_empty_plan():
    assert PC.generate_missing_positions({"new": {p: 0 for p in PC.PHASES}}) == []


def test_generate_missing_positions_are_unique():
    plan = {"new": {"contact": 30, "bar": 0, "bearoff": 15, "race": 8, "closed": 0}}
    positions = PC.generate_missing_positions(plan, seed=55, pool_factor=8.0)
    boards = [tuple(pos["board"]) for pos in positions]
    assert len(boards) == len(set(boards))


def test_combine_reuse_total_and_shares():
    positions = PC.generate_phase_positions(200, seed=57)
    dataset = _synthetic_dataset(positions)
    plan = PC.plan_reuse(dataset, count=200, seed=19)
    new_positions = PC.generate_missing_positions(plan, seed=59, pool_factor=8.0)
    new_dataset = _synthetic_dataset(new_positions) if new_positions else None
    combined = PC.combine_reuse(dataset, plan, new_dataset)
    assert len(combined) == 200
    assert combined.meta.get("phaseBalanced") is True
    phases = PC.position_phases(combined)
    histogram = {phase: phases.count(phase) for phase in PC.PHASES}
    for phase in PC.PHASES:
        assert histogram[phase] == plan["quotas"].get(phase, 0)


def test_combine_reuse_without_new_dataset():
    positions = PC.generate_phase_positions(200, seed=61)
    dataset = _synthetic_dataset(positions)
    plan = PC.plan_reuse(dataset, count=100, seed=19)
    combined = PC.combine_reuse(dataset, plan, None)
    assert len(combined) == 100
