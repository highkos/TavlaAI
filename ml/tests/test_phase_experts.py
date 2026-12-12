"""F8-15 -- faz uzmani testleri."""

from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np
import pytest

import gnubg_distill
import gnubg_er
import phase_experts
import phase_split
from er_harness import classify_phase
from tools import reference_gen as refgen


def _random_positions(count: int, seed: int = 11) -> list[tuple]:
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


def _vector_block(count: int, seed: int = 11, perspective: int = 1) -> np.ndarray:
    positions = _random_positions(count, seed)
    return np.asarray(
        [
            gnubg_er.vectorize(b, wo, bo, perspective=perspective)
            for b, wo, bo in positions
        ],
        dtype=np.float32,
    )


def _dataset(positions: list[tuple], *, per_position: int = 3) -> gnubg_distill.PolicyDataset:
    """Her pozisyon icin ``per_position`` aday iceren kucuk bir veri kumesi."""
    vectors: list[np.ndarray] = []
    offsets = [0]
    best: list[int] = []
    values: list[float] = []
    equities: list[float] = []
    for board, white_off, black_off in positions:
        block = np.asarray(
            [
                gnubg_er.vectorize(board, white_off, black_off, perspective=1)
                for _ in range(per_position)
            ],
            dtype=np.float32,
        )
        vectors.append(block)
        offsets.append(offsets[-1] + per_position)
        best.append(0)
        values.append(0.1)
        equities.extend([0.1] * per_position)
    x = np.concatenate(vectors)
    return gnubg_distill.PolicyDataset(
        x=x,
        offsets=np.asarray(offsets, dtype=np.int64),
        best=np.asarray(best, dtype=np.int32),
        y=np.asarray(values, dtype=np.float32),
        cand_equity=np.asarray(equities, dtype=np.float32),
    )


# ----------------------------------------------------------------------
# Toplu cozum
# ----------------------------------------------------------------------


@pytest.mark.parametrize("perspective", [1, -1])
def test_devectorize_batch_matches_scalar(perspective):
    block = _vector_block(80, perspective=perspective)
    boards, white_off, black_off = phase_experts.devectorize_batch(block, perspective)
    for i in range(block.shape[0]):
        want_board, want_white, want_black = phase_split.devectorize(
            block[i], perspective
        )
        assert list(boards[i]) == want_board
        assert (int(white_off[i]), int(black_off[i])) == (want_white, want_black)


def test_devectorize_batch_rejects_bad_shape():
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.devectorize_batch(np.zeros((3, 10), dtype=np.float32))


def test_devectorize_batch_rejects_bad_perspective():
    block = _vector_block(2)
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.devectorize_batch(block, 0)


def test_phases_of_boards_matches_classify_phase():
    block = _vector_block(120)
    boards, _, _ = phase_experts.devectorize_batch(block, 1)
    got = phase_experts.phases_of_boards(boards)
    for i in range(boards.shape[0]):
        assert got[i] == classify_phase(list(boards[i]), 1)


def test_phases_of_vectors_matches_scalar_phase():
    block = _vector_block(120)
    got = phase_experts.phases_of_vectors(block, 1)
    for i in range(block.shape[0]):
        assert got[i] == phase_split.phase_of_vector(block[i], 1)


def test_phases_of_vectors_is_perspective_invariant():
    block = _vector_block(60, perspective=-1)
    assert list(phase_experts.phases_of_vectors(block, 1)) == list(
        phase_experts.phases_of_vectors(block, -1)
    )


def test_phases_of_vectors_chunking_is_transparent():
    block = _vector_block(50)
    whole = phase_experts.phases_of_vectors(block, 1, chunk=1000)
    pieces = phase_experts.phases_of_vectors(block, 1, chunk=7)
    assert list(whole) == list(pieces)


def test_phases_of_vectors_rejects_bad_chunk():
    block = _vector_block(2)
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.phases_of_vectors(block, 1, chunk=0)


def test_phases_of_boards_rejects_bad_shape():
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.phases_of_boards(np.zeros((2, 5), dtype=np.int16))


# ----------------------------------------------------------------------
# Aday maskeleme
# ----------------------------------------------------------------------


def test_candidate_masks_partition_every_candidate():
    phases = ["contact", "race", "bar", "bearoff", "closed", "contact"]
    masks = phase_experts.candidate_masks(phases)
    total = np.zeros(len(phases), dtype=np.int32)
    for group in phase_experts.EXPERTS:
        total += masks[group].astype(np.int32)
    assert list(total) == [1] * len(phases)


def test_subset_candidates_keeps_only_masked_candidates():
    dataset = _dataset(_random_positions(4), per_position=3)
    mask = np.zeros(dataset.x.shape[0], dtype=bool)
    mask[0] = True
    mask[3] = True
    mask[4] = True
    part = phase_experts.subset_candidates(dataset, mask)
    assert len(part) == 2
    assert part.x.shape[0] == 3
    assert list(np.diff(part.offsets)) == [1, 2]
    assert list(part.best) == [0, 0]


def test_subset_candidates_drops_positions_whose_best_is_masked():
    dataset = _dataset(_random_positions(2), per_position=3)
    mask = np.ones(dataset.x.shape[0], dtype=bool)
    mask[0] = False
    part = phase_experts.subset_candidates(dataset, mask)
    assert len(part) == 1
    assert list(np.diff(part.offsets)) == [3]


def test_subset_candidates_remaps_best_index():
    dataset = _dataset(_random_positions(1), per_position=3)
    dataset.best = np.asarray([2], dtype=np.int32)
    mask = np.asarray([False, True, True], dtype=bool)
    part = phase_experts.subset_candidates(dataset, mask)
    assert list(part.best) == [1]


def test_subset_candidates_rejects_bad_mask_length():
    dataset = _dataset(_random_positions(2), per_position=2)
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.subset_candidates(dataset, np.ones(3, dtype=bool))


def test_subset_candidates_rejects_empty_result():
    dataset = _dataset(_random_positions(2), per_position=2)
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.subset_candidates(dataset, np.zeros(dataset.x.shape[0], dtype=bool))


def test_split_candidates_covers_all_candidates():
    dataset = _dataset(_random_positions(6), per_position=3)
    parts = phase_experts.split_candidates(dataset)
    assert set(parts) == set(phase_experts.EXPERTS)
    kept = sum(int(part.x.shape[0]) for part in parts.values())
    assert kept <= int(dataset.x.shape[0])
    assert kept > 0


def test_phase_stats_counts_are_consistent():
    dataset = _dataset(_random_positions(6), per_position=3)
    stats = phase_experts.phase_stats(dataset)
    assert stats["positions"] == len(dataset)
    assert stats["candidates"] == int(dataset.x.shape[0])
    assert sum(stats["candidatePhases"].values()) == stats["candidates"]
    assert sum(stats["positionPhases"].values()) == stats["positions"]
    assert sum(stats["candidateGroups"].values()) == stats["candidates"]


# ----------------------------------------------------------------------
# Yaris korpusu
# ----------------------------------------------------------------------


def _race_corpus(count: int = 3) -> dict:
    import race_corpus

    positions = race_corpus.generate_race_positions(count, seed=3)
    for index, position in enumerate(positions):
        board = position["board"]
        turn = int(position["turn"])
        candidates = [
            {"board": list(board), "whiteOff": 0, "blackOff": 0},
            {"board": list(board), "whiteOff": 0, "blackOff": 0},
        ]
        position["candidates"] = candidates
        position["labels"] = {
            "money": {
                "equities": [0.25, None],
                "moves": ["a", None],
                "bestIndex": 0,
                "bestMove": "a",
                "bestEquity": 0.25,
                "hintCount": 2,
                "mappingFailures": [],
            }
        }
    return {"version": 1, "kind": "race", "positions": positions}


def test_race_corpus_dataset_builds_vectors():
    corpus = _race_corpus(3)
    dataset = phase_experts.race_corpus_dataset(corpus)
    assert len(dataset) == 3
    assert dataset.x.shape == (6, gnubg_er.VECTOR_SIZE)
    assert list(dataset.best) == [0, 0, 0]
    assert list(dataset.y) == [0.25, 0.25, 0.25]
    assert dataset.has_cand_equity()
    assert np.isnan(dataset.cand_equity[1])


def test_race_corpus_dataset_marks_unlabelled_candidates_nan():
    corpus = _race_corpus(1)
    dataset = phase_experts.race_corpus_dataset(corpus)
    assert int(np.isnan(dataset.cand_equity).sum()) == 1


def test_race_corpus_dataset_rejects_empty_corpus():
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.race_corpus_dataset({"positions": []})


def test_race_corpus_dataset_skips_mapping_failures():
    corpus = _race_corpus(2)
    corpus["positions"][0]["labels"]["money"]["mappingFailures"] = [{"move": "x"}]
    dataset = phase_experts.race_corpus_dataset(corpus)
    assert len(dataset) == 1
    assert dataset.meta["skipped"] == 1


def test_race_corpus_dataset_rejects_missing_context():
    corpus = _race_corpus(2)
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.race_corpus_dataset(corpus, context="dmp")


def test_race_corpus_dataset_vectors_are_race_phase():
    corpus = _race_corpus(4)
    dataset = phase_experts.race_corpus_dataset(corpus)
    phases = phase_experts.phases_of_vectors(dataset.x, 1)
    assert set(phases) == {"race"}


# ----------------------------------------------------------------------
# Egitim
# ----------------------------------------------------------------------


def test_load_warm_start_reports_missing_and_unexpected(tmp_path):
    import torch
    from model import VECTOR_SIZE, build_model

    source = build_model(VECTOR_SIZE, seed=1, output_version=2, profile="small")
    path = tmp_path / "checkpoint.pt"
    torch.save({"model": source.state_dict()}, path)

    target = build_model(VECTOR_SIZE, seed=2, output_version=2, profile="small")
    info = phase_experts.load_warm_start(target, path)
    assert info["missing"] == []
    assert info["unexpected"] == []


def test_load_warm_start_rejects_payload_without_model(tmp_path):
    import torch
    from model import VECTOR_SIZE, build_model

    path = tmp_path / "checkpoint.pt"
    torch.save({"other": 1}, path)
    model = build_model(VECTOR_SIZE, seed=1, output_version=2, profile="small")
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.load_warm_start(model, path)


def test_train_expert_smoke(tmp_path):
    dataset = _dataset(_random_positions(8), per_position=3)
    model, report = phase_experts.train_expert(
        dataset,
        profile="small",
        steps=4,
        batch=4,
        val_fraction=0.25,
        eval_every=2,
        patience=0,
        lr_schedule="none",
        seed=0,
        quiet=True,
    )
    assert report["profile"] == "small"
    assert report["params"] > 0
    assert report["datasetStats"]["count"] == len(dataset)
    assert model is not None


def test_train_expert_rejects_unknown_profile():
    dataset = _dataset(_random_positions(2), per_position=2)
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.train_expert(dataset, profile="nope", steps=1, quiet=True)


def test_train_expert_reports_early_stop_ratio():
    dataset = _dataset(_random_positions(8), per_position=3)
    _, report = phase_experts.train_expert(
        dataset,
        profile="small",
        steps=4,
        batch=4,
        val_fraction=0.25,
        eval_every=2,
        patience=0,
        lr_schedule="none",
        seed=0,
        quiet=True,
    )
    assert report["stoppedEarly"] is False
    assert report["earlyStopRatio"] == pytest.approx(1.0)


def test_train_expert_warns_when_early_stopping_truncates(monkeypatch, capsys):
    import gnubg_distill

    dataset = _dataset(_random_positions(8), per_position=3)

    def fake_train(model, dataset, **kwargs):  # noqa: ARG001
        return {
            "steps": 40000,
            "stepsRun": 4000,
            "stoppedEarly": True,
            "earlyStopRatio": 0.1,
        }

    monkeypatch.setattr(gnubg_distill, "train_policy_head", fake_train)
    _, report = phase_experts.train_expert(
        dataset, profile="small", steps=40000, quiet=True
    )
    assert report["earlyStopRatio"] == pytest.approx(0.1)
    err = capsys.readouterr().err
    assert "UYARI" in err
    assert "4000/40000" in err


def test_train_expert_stays_quiet_when_early_stop_is_late(monkeypatch, capsys):
    import gnubg_distill

    dataset = _dataset(_random_positions(8), per_position=3)

    def fake_train(model, dataset, **kwargs):  # noqa: ARG001
        return {
            "steps": 40000,
            "stepsRun": 36000,
            "stoppedEarly": True,
            "earlyStopRatio": 0.9,
        }

    monkeypatch.setattr(gnubg_distill, "train_policy_head", fake_train)
    phase_experts.train_expert(dataset, profile="small", steps=40000, quiet=True)
    assert "UYARI" not in capsys.readouterr().err


# ----------------------------------------------------------------------
# Degerlendirme
# ----------------------------------------------------------------------


def test_validation_indices_matches_training_split():
    n = 40
    got = phase_experts.validation_indices(n, val_fraction=0.25, seed=5)
    perm = np.random.default_rng(5).permutation(n)
    want = np.sort(perm[: int(round(n * 0.25))])
    assert list(got) == list(want)
    assert list(got) == sorted(got)


def test_validation_indices_is_deterministic():
    a = phase_experts.validation_indices(30, val_fraction=0.2, seed=3)
    b = phase_experts.validation_indices(30, val_fraction=0.2, seed=3)
    assert list(a) == list(b)


def test_validation_indices_rejects_full_split():
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.validation_indices(10, val_fraction=1.0, seed=0)


def test_evaluate_dataset_reports_metrics():
    from model import VECTOR_SIZE, build_model

    dataset = _dataset(_random_positions(8), per_position=3)
    model = build_model(VECTOR_SIZE, seed=0, output_version=2, profile="small")
    result = phase_experts.evaluate_dataset(
        model, dataset, val_fraction=0.25, seed=0, batch=4
    )
    assert result["positions"] == 2
    assert 0.0 <= result["top1"] <= 1.0
    assert result["valueMse"] >= 0.0
    assert result["er"] is not None
    assert result["erPositions"] == 2


def test_evaluate_dataset_rejects_empty_dataset():
    from model import VECTOR_SIZE, build_model

    dataset = _dataset(_random_positions(2), per_position=2)
    empty = phase_experts.empty_dataset(dataset)
    model = build_model(VECTOR_SIZE, seed=0, output_version=2, profile="small")
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.evaluate_dataset(model, empty)


def test_evaluate_dataset_accepts_symmetric_model():
    """F8-47: ``HigginsNet`` 2-B girdi bekler; 3-B verilirse patlar.

    ``forward`` icinde ``x.index_select(1, flip_index)`` 221'lik ozellik
    eksenini cevirir. ``evaluate_dataset`` partiyi ``[k, width, 221]`` olarak
    kurdugu icin indeks aday eksenine uygulaniyordu ve ``width < 221`` olan
    her partide ``srcIndex < srcSelectDimSize`` assert'i patliyordu. Simetrik
    olmayan modellerde gorunmuyordu cunku onlarin ``forward``'unda cevirme yok.
    """
    from model import VECTOR_SIZE, build_model

    dataset = _dataset(_random_positions(8), per_position=3)
    model = build_model(
        VECTOR_SIZE,
        seed=0,
        output_version=2,
        profile="small",
        symmetry=True,
        symmetry_mode="higgins-value",
    )
    result = phase_experts.evaluate_dataset(
        model, dataset, val_fraction=0.25, seed=0, batch=4
    )
    assert result["positions"] == 2
    assert 0.0 <= result["top1"] <= 1.0
    assert result["erPositions"] == 2


# ----------------------------------------------------------------------
# CLI


def test_cli_race_npz_and_stats(tmp_path):
    corpus_path = tmp_path / "race.json"
    corpus_path.write_text(json.dumps(_race_corpus(3)), encoding="utf-8")
    npz = tmp_path / "race.npz"
    assert phase_experts.main(["race-npz", "--corpus", str(corpus_path), "--out", str(npz)]) == 0
    assert npz.exists()

    stats_path = tmp_path / "stats.json"
    assert phase_experts.main(["stats", "--data", str(npz), "--out", str(stats_path)]) == 0
    stats = json.loads(stats_path.read_text(encoding="utf-8"))
    assert stats["positions"] == 3
    assert stats["candidatePhases"]["race"] == 6


def test_cli_prepare_writes_groups(tmp_path):
    dataset = _dataset(_random_positions(10), per_position=3)
    data = tmp_path / "data.npz"
    gnubg_distill.save_policy_dataset(dataset, data)
    out_dir = tmp_path / "prep"
    assert (
        phase_experts.main(
            [
                "prepare",
                "--data",
                str(data),
                "--out-dir",
                str(out_dir),
                "--val-fraction",
                "0.2",
                "--seed",
                "1",
            ]
        )
        == 0
    )
    summary = json.loads((out_dir / "prepare.json").read_text(encoding="utf-8"))
    assert summary["valFraction"] == 0.2
    assert summary["seed"] == 1
    names = set(summary["groups"])
    assert {"all", "all_val"} <= names
    for group in phase_experts.EXPERTS:
        assert ("train_%s" % (group,)) in names
        assert ("val_%s" % (group,)) in names
        assert (out_dir / ("train_%s.npz" % (group,))).exists()
        assert (out_dir / ("val_%s.npz" % (group,))).exists()
    assert summary["groups"]["all"]["positions"] == 8
    assert summary["groups"]["all_val"]["positions"] == 2


def test_prepare_splits_has_no_position_overlap():
    dataset = _dataset(_random_positions(20), per_position=3)
    splits = phase_experts.prepare_splits(dataset, val_fraction=0.25, seed=2)
    assert len(splits["trainAll"]) + len(splits["valAll"]) == len(dataset)
    train_total = sum(len(part) for part in splits["train"].values())
    val_total = sum(len(part) for part in splits["val"].values())
    assert train_total == len(splits["trainAll"])
    assert val_total == len(splits["valAll"])


def test_prepare_splits_appends_extra_race():
    dataset = _dataset(_random_positions(10), per_position=3)
    extra = _dataset(_random_positions(4), per_position=2)
    base = phase_experts.prepare_splits(dataset, val_fraction=0.2, seed=0)
    merged = phase_experts.prepare_splits(
        dataset, val_fraction=0.2, seed=0, extra_race=extra
    )
    assert len(merged["train"]["race"]) == len(base["train"]["race"]) + len(extra)
    assert len(merged["val"]["race"]) == len(base["val"]["race"])
    # trainAll grup egitim kumelerinin birlesimi olmali (F8-15.13).
    assert len(merged["trainAll"]) == len(base["trainAll"]) + len(extra)
    assert len(merged["valAll"]) == len(base["valAll"])
    assert sum(len(p) for p in merged["train"].values()) == len(merged["trainAll"])


def test_split_dataset_partitions_positions():
    dataset = _dataset(_random_positions(20), per_position=3)
    train, val = phase_experts.split_dataset(dataset, val_fraction=0.25, seed=3)
    assert len(train) + len(val) == len(dataset)
    assert len(val) == 5
    assert train.x.shape[0] + val.x.shape[0] == dataset.x.shape[0]


def test_split_dataset_matches_prepare_splits():
    dataset = _dataset(_random_positions(20), per_position=3)
    train, val = phase_experts.split_dataset(dataset, val_fraction=0.2, seed=5)
    splits = phase_experts.prepare_splits(dataset, val_fraction=0.2, seed=5)
    assert len(val) == len(splits["valAll"])
    assert len(train) == len(splits["trainAll"])
    assert np.array_equal(val.best, splits["valAll"].best)
    assert np.array_equal(train.best, splits["trainAll"].best)


def test_split_dataset_rejects_full_split():
    dataset = _dataset(_random_positions(4), per_position=2)
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.split_dataset(dataset, val_fraction=1.0, seed=0)


def test_split_dataset_rejects_empty_dataset():
    dataset = _dataset(_random_positions(2), per_position=2)
    empty = phase_experts.empty_dataset(dataset)
    with pytest.raises(phase_experts.PhaseExpertError):
        phase_experts.split_dataset(empty, val_fraction=0.2, seed=0)


def test_cli_race_npz_val_out(tmp_path):
    corpus_path = tmp_path / "race.json"
    corpus_path.write_text(json.dumps(_race_corpus(5)), encoding="utf-8")
    train_npz = tmp_path / "race_train.npz"
    val_npz = tmp_path / "race_val.npz"
    assert (
        phase_experts.main(
            [
                "race-npz",
                "--corpus",
                str(corpus_path),
                "--out",
                str(train_npz),
                "--val-out",
                str(val_npz),
                "--val-fraction",
                "0.4",
                "--seed",
                "0",
            ]
        )
        == 0
    )
    train = gnubg_distill.load_policy_dataset(train_npz)
    val = gnubg_distill.load_policy_dataset(val_npz)
    assert len(train) == 3
    assert len(val) == 2
    assert len(train) + len(val) == 5
def test_split_dataset_zero_fraction_returns_empty_val():
    dataset = _dataset(_random_positions(8), per_position=2)
    train, val = phase_experts.split_dataset(dataset, val_fraction=0.0, seed=0)
    assert len(train) == len(dataset)
    assert len(val) == 0
    assert val.x.shape[1] == dataset.x.shape[1]
