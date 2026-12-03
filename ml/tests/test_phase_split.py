"""F8-15 -- faz bolumlemesi testleri."""

from __future__ import annotations

import random
from pathlib import Path

import numpy as np
import pytest

import gnubg_er
import phase_split
from er_harness import classify_phase
from tools import reference_gen as refgen


def _random_positions(count: int, seed: int = 7) -> list[tuple]:
    rng = random.Random(seed)
    out: list[tuple] = []
    while len(out) < count:
        board = list(refgen.START_BOARD)
        white_off = black_off = 0
        turn = 1 if rng.random() < 0.5 else -1
        for _ in range(rng.randint(0, 50)):
            d1, d2 = rng.randint(1, 6), rng.randint(1, 6)
            dice = [d1] * 4 if d1 == d2 else [d1, d2]
            _, states = refgen.legal_after_states(board, turn, dice, white_off, black_off)
            if not states:
                break
            board, white_off, black_off = rng.choice(sorted(states))
            turn = -turn
        if white_off >= 15 or black_off >= 15:
            continue
        out.append((board, white_off, black_off))
    return out


@pytest.mark.parametrize("perspective", [1, -1])
def test_devectorize_round_trips_exactly(perspective):
    for board, white_off, black_off in _random_positions(120):
        vector = gnubg_er.vectorize(
            board, white_off, black_off, perspective=perspective
        )
        got_board, got_white, got_black = phase_split.devectorize(vector, perspective)
        assert got_board == list(board)
        assert (got_white, got_black) == (white_off, black_off)


def test_devectorize_preserves_checker_count():
    for board, white_off, black_off in _random_positions(60):
        vector = gnubg_er.vectorize(board, white_off, black_off, perspective=1)
        got_board, got_white, got_black = phase_split.devectorize(vector, 1)
        total = sum(abs(c) for c in got_board) + got_white + got_black
        assert total == 30


def test_devectorize_rejects_bad_perspective():
    vector = gnubg_er.vectorize(refgen.START_BOARD, 0, 0, perspective=1)
    with pytest.raises(phase_split.PhaseSplitError):
        phase_split.devectorize(vector, 0)


def test_devectorize_rejects_bad_length():
    with pytest.raises(phase_split.PhaseSplitError):
        phase_split.devectorize([0.0] * 10, 1)


def test_phase_of_vector_matches_classify_phase():
    for board, white_off, black_off in _random_positions(80):
        vector = gnubg_er.vectorize(board, white_off, black_off, perspective=1)
        assert phase_split.phase_of_vector(vector, 1) == classify_phase(board, 1)


def test_phase_of_vector_is_perspective_symmetric():
    for board, white_off, black_off in _random_positions(60):
        white_view = gnubg_er.vectorize(board, white_off, black_off, perspective=1)
        black_view = gnubg_er.vectorize(board, white_off, black_off, perspective=-1)
        assert phase_split.phase_of_vector(white_view, 1) == phase_split.phase_of_vector(
            black_view, -1
        )


def test_start_board_is_contact():
    vector = gnubg_er.vectorize(refgen.START_BOARD, 0, 0, perspective=1)
    assert phase_split.phase_of_vector(vector) == "contact"


def test_bar_position_is_bar():
    board = list(refgen.START_BOARD)
    board[0] = 1
    board[6] = 0
    vector = gnubg_er.vectorize(board, 0, 0, perspective=1)
    assert phase_split.phase_of_vector(vector) == "bar"


def test_group_of_phase_covers_every_phase():
    for phase in phase_split.GROUP_OF_PHASE:
        assert phase_split.group_of_phase(phase) in phase_split.GROUPS


def test_group_of_phase_rejects_unknown():
    with pytest.raises(phase_split.PhaseSplitError):
        phase_split.group_of_phase("nope")


def test_group_masks_partition_the_input():
    phases = ["contact", "race", "bar", "bearoff", "closed", "contact"]
    masks = phase_split.group_masks(phases)
    total = np.zeros(len(phases), dtype=int)
    for mask in masks.values():
        total += mask.astype(int)
    assert total.tolist() == [1] * len(phases)
    assert masks["contact"].tolist() == [True, False, False, False, False, True]
    assert masks["race"].tolist() == [False, True, False, False, False, False]
    assert masks["other"].tolist() == [False, False, True, True, True, False]


def test_phase_histogram_counts_every_phase():
    phases = ["contact", "race", "bar", "bar"]
    counts = phase_split.phase_histogram(phases)
    assert counts["contact"] == 1
    assert counts["race"] == 1
    assert counts["bar"] == 2
    assert counts["bearoff"] == 0
    assert set(counts) == set(phase_split.GROUP_OF_PHASE)


def test_phase_histogram_rejects_unknown():
    with pytest.raises(phase_split.PhaseSplitError):
        phase_split.phase_histogram(["contact", "nope"])


def test_group_histogram_aggregates():
    phases = ["contact", "bar", "bearoff", "closed", "race"]
    counts = phase_split.group_histogram(phases)
    assert counts == {"contact": 1, "race": 1, "other": 3}


def test_label_phases_returns_object_array():
    vectors = [
        gnubg_er.vectorize(refgen.START_BOARD, 0, 0, perspective=1)
        for _ in range(3)
    ]
    labels = phase_split.label_phases(vectors)
    assert labels.dtype == object
    assert labels.tolist() == ["contact", "contact", "contact"]


class _FakeDataset:
    def __init__(self, n: int):
        self.n = n

    def __len__(self):
        return self.n

    def subset(self, mask):
        assert len(mask) == self.n
        return [i for i, keep in enumerate(mask) if keep]


def test_split_dataset_uses_boolean_masks():
    dataset = _FakeDataset(4)
    phases = ["contact", "race", "bar", "contact"]
    parts = phase_split.split_dataset(dataset, phases)
    assert parts["contact"] == [0, 3]
    assert parts["race"] == [1]
    assert parts["other"] == [2]


def test_split_dataset_rejects_length_mismatch():
    with pytest.raises(phase_split.PhaseSplitError):
        phase_split.split_dataset(_FakeDataset(3), ["contact"])


def test_check_groups_reports_short_groups():
    violations = phase_split.check_groups(["contact", "contact"], min_per_group=1)
    assert any(v.startswith("race:") for v in violations)
    assert any(v.startswith("other:") for v in violations)
    assert not any(v.startswith("contact:") for v in violations)


def test_check_groups_passes_when_satisfied():
    phases = ["contact", "race", "bar"]
    assert phase_split.check_groups(phases, min_per_group=1) == []


CORPUS_100K = Path("ml/runs/capacity100k_rd/policy_100k_rd.npz")


@pytest.mark.skipif(not CORPUS_100K.exists(), reason="100K korpusu yok")
def test_100k_corpus_phase_distribution_is_contact_heavy():
    """F8-15 bulgusu: 100K korpusu yapisal olarak temas/bar agirlikli.

    Bu test dagilimi kilitler; korpus yeniden uretilirse ve yaris orani
    anlamli degisirse haber verir.
    """
    data = np.load(CORPUS_100K, allow_pickle=False)
    x = data["x"]
    offsets = data["offsets"]
    n = len(offsets) - 1
    sample = range(0, n, max(1, n // 2000))
    phases = [phase_split.phase_of_vector(x[offsets[i]], 1) for i in sample]
    counts = phase_split.group_histogram(phases)
    total = sum(counts.values())
    assert counts["contact"] / total > 0.5
    assert counts["race"] / total < 0.05
