"""Test F8-06: 3T hedefinin egitim hattina baglanmasi.

`ml/gnubg_distill.py` politika/deger hedefini gnubg 2-ply equity'sinden alir.
F8-06 ile **3T kesik rollout** degeri ikinci bir hedef kaynagi olarak eklendi:
`PolicyPosition.candidate_3t` -> `PolicyDataset.cand_3t` -> npz ->
`train_policy_head(target_source="3t")`.

Bu dosya hatti gnubg ve torch **calistirmadan** dogrular.
"""

from __future__ import annotations

import numpy as np
import pytest

import gnubg_distill as gd


def _position(n: int = 3, *, with_3t: bool = True, with_equity: bool = True):
    vectors = [[float(i + j) for j in range(221)] for i in range(n)]
    return gd.PolicyPosition(
        vectors=vectors,
        best_index=0,
        best_equity=0.25,
        turn=1,
        dice=(3, 4),
        best_move="8/5 6/2",
        candidates=n,
        mapping_failures=0,
        best_dist=[0.1, 0.2, 0.3, 0.2, 0.1, 0.1],
        candidate_equities=[0.25, 0.1, -0.2][:n] if with_equity else None,
        candidate_3t=[0.31, 0.12, -0.18][:n] if with_3t else None,
    )


# ----------------------------------------------------------------------
# PolicyPosition / PolicyDataset tasima
# ----------------------------------------------------------------------


def test_f806_position_defaults_to_no_3t() -> None:
    pos = gd.PolicyPosition(
        vectors=[[0.0] * 221],
        best_index=0,
        best_equity=0.0,
        turn=1,
        dice=(1, 1),
        best_move="x",
        candidates=1,
        mapping_failures=0,
    )
    assert pos.candidate_3t is None
    assert pos.to_dict()["has3t"] is False


def test_f806_position_to_dict_reports_has3t() -> None:
    assert _position().to_dict()["has3t"] is True


def test_f806_build_dataset_carries_cand_3t() -> None:
    ds = gd.build_policy_dataset([_position(), _position()])
    assert ds.has_cand_3t()
    assert ds.cand_3t.shape == (6,)
    assert ds.cand_3t[0] == pytest.approx(0.31)
    assert ds.cand_3t[2] == pytest.approx(-0.18)


def test_f806_build_dataset_without_3t_leaves_column_none() -> None:
    ds = gd.build_policy_dataset([_position(with_3t=False)])
    assert not ds.has_cand_3t()
    assert ds.cand_3t is None


def test_f806_build_dataset_drops_column_when_any_position_lacks_3t() -> None:
    ds = gd.build_policy_dataset([_position(), _position(with_3t=False)])
    assert not ds.has_cand_3t()


def test_f806_build_dataset_drops_column_on_length_mismatch() -> None:
    bad = _position()
    bad.candidate_3t = [0.1, 0.2]  # 3 aday var, 2 deger
    ds = gd.build_policy_dataset([bad])
    assert not ds.has_cand_3t()


def test_f806_stats_report_cand3t() -> None:
    stats = gd.build_policy_dataset([_position()]).stats()
    assert stats["hasCand3t"] is True
    assert stats["cand3tMissing"] == 0


def test_f806_stats_report_missing_cand3t_as_none() -> None:
    stats = gd.build_policy_dataset([_position(with_3t=False)]).stats()
    assert stats["hasCand3t"] is False
    assert stats["cand3tMissing"] is None


# ----------------------------------------------------------------------
# target_column secimi
# ----------------------------------------------------------------------


def test_f806_target_column_gnubg_returns_cand_equity() -> None:
    ds = gd.build_policy_dataset([_position()])
    assert ds.target_column("gnubg") is ds.cand_equity


def test_f806_target_column_3t_returns_cand_3t() -> None:
    ds = gd.build_policy_dataset([_position()])
    assert ds.target_column("3t") is ds.cand_3t


def test_f806_target_column_3t_is_none_without_column() -> None:
    ds = gd.build_policy_dataset([_position(with_3t=False)])
    assert ds.target_column("3t") is None


def test_f806_target_column_rejects_unknown_source() -> None:
    ds = gd.build_policy_dataset([_position()])
    with pytest.raises(ValueError):
        ds.target_column("rollout")


# ----------------------------------------------------------------------
# npz G/C ve birlestirme
# ----------------------------------------------------------------------


def test_f806_save_load_roundtrip_preserves_cand_3t(tmp_path) -> None:
    ds = gd.build_policy_dataset([_position(), _position()])
    path = tmp_path / "d.npz"
    gd.save_policy_dataset(ds, path)
    back = gd.load_policy_dataset(path)
    assert back.has_cand_3t()
    np.testing.assert_allclose(back.cand_3t, ds.cand_3t, rtol=0, atol=1e-6)


def test_f806_load_old_dataset_without_cand_3t(tmp_path) -> None:
    ds = gd.build_policy_dataset([_position(with_3t=False)])
    path = tmp_path / "old.npz"
    gd.save_policy_dataset(ds, path)
    back = gd.load_policy_dataset(path)
    assert not back.has_cand_3t()


def test_f806_concat_keeps_cand_3t_when_all_parts_have_it() -> None:
    a = gd.build_policy_dataset([_position()])
    b = gd.build_policy_dataset([_position()])
    merged = gd.concat_policy_datasets([a, b])
    assert merged.has_cand_3t()
    assert merged.cand_3t.shape == (6,)


def test_f806_concat_drops_cand_3t_when_a_part_lacks_it() -> None:
    a = gd.build_policy_dataset([_position()])
    b = gd.build_policy_dataset([_position(with_3t=False)])
    merged = gd.concat_policy_datasets([a, b])
    assert not merged.has_cand_3t()


def test_f806_subset_keeps_cand_3t() -> None:
    ds = gd.build_policy_dataset([_position(), _position()])
    sub = ds.subset([0])
    assert sub.has_cand_3t()
    assert sub.cand_3t.shape == (3,)


# ----------------------------------------------------------------------
# train_policy_head dogrulamalari (torch gerekmez: erken ValueError)
# ----------------------------------------------------------------------


def test_f806_train_rejects_unknown_target_source() -> None:
    ds = gd.build_policy_dataset([_position()])
    with pytest.raises(ValueError):
        gd.train_policy_head(None, ds, steps=1, target_source="cube")


def test_f806_train_3t_target_requires_cand_3t() -> None:
    ds = gd.build_policy_dataset([_position(with_3t=False)])
    with pytest.raises(ValueError):
        gd.train_policy_head(
            None, ds, steps=1, policy_temperature=0.1, target_source="3t"
        )


def test_f806_select_temperature_3t_requires_cand_3t() -> None:
    ds = gd.build_policy_dataset([_position(with_3t=False)])
    with pytest.raises(ValueError):
        gd.select_policy_temperature(None, ds, target_source="3t")


# ----------------------------------------------------------------------
# label_policy_positions: rollout_3t kancasi
# ----------------------------------------------------------------------


class _FakeHint:
    def __init__(self, equity: float, move: str) -> None:
        self.equity = equity
        self.move = move


class _FakeReferee:
    """``hint`` cagrisini sabit bir equity listesine cevirir."""

    def __init__(self, equities) -> None:
        self._equities = list(equities)

    def hint(self, board, turn, dice):
        return [_FakeHint(e, "m%d" % i) for i, e in enumerate(self._equities)], ""


def _case_stub(monkeypatch, n_candidates: int) -> None:
    """``afterstate_case`` yerine ``n_candidates`` adayli sahte bir vaka koyar."""

    def fake_case(board, turn, dice, wo, bo):
        return {
            "turn": int(turn),
            "afterStates": [
                {"board": [0] * 26, "whiteOff": 0, "blackOff": 0}
                for _ in range(n_candidates)
            ],
        }

    monkeypatch.setattr(gd, "afterstate_case", fake_case)


def test_f806_label_policy_positions_writes_candidate_3t(monkeypatch) -> None:
    import gnubg_er
    import gnubg_hint

    _case_stub(monkeypatch, 3)
    monkeypatch.setattr(
        gnubg_er, "vectorize", lambda b, w, k, perspective=1: [0.0] * 221
    )
    monkeypatch.setattr(gnubg_hint, "map_hints", lambda hints, case: (
        [(h, i) for i, h in enumerate(hints)], []
    ))

    labeled, skipped = gd.label_policy_positions(
        _FakeReferee([0.2, 0.1, -0.1]),
        [([0] * 26, 1, [3, 4], 0, 0)],
        rollout_3t=lambda case: [0.3, 0.15, -0.05],
    )
    assert not skipped
    assert len(labeled) == 1
    assert labeled[0].candidate_3t == pytest.approx([0.3, 0.15, -0.05])


def test_f806_label_policy_positions_without_rollout_leaves_3t_none(monkeypatch) -> None:
    import gnubg_er
    import gnubg_hint

    _case_stub(monkeypatch, 2)
    monkeypatch.setattr(
        gnubg_er, "vectorize", lambda b, w, k, perspective=1: [0.0] * 221
    )
    monkeypatch.setattr(gnubg_hint, "map_hints", lambda hints, case: (
        [(h, i) for i, h in enumerate(hints)], []
    ))

    labeled, _ = gd.label_policy_positions(
        _FakeReferee([0.2, 0.1]), [([0] * 26, 1, [3, 4], 0, 0)]
    )
    assert labeled[0].candidate_3t is None


def test_f806_label_policy_positions_records_3t_failure(monkeypatch) -> None:
    import gnubg_er
    import gnubg_hint

    _case_stub(monkeypatch, 2)
    monkeypatch.setattr(
        gnubg_er, "vectorize", lambda b, w, k, perspective=1: [0.0] * 221
    )
    monkeypatch.setattr(gnubg_hint, "map_hints", lambda hints, case: (
        [(h, i) for i, h in enumerate(hints)], []
    ))

    def boom(case):
        raise RuntimeError("rollout patladi")

    labeled, skipped = gd.label_policy_positions(
        _FakeReferee([0.2, 0.1]), [([0] * 26, 1, [3, 4], 0, 0)], rollout_3t=boom
    )
    assert labeled[0].candidate_3t is None
    assert any("3T hedefi alinamadi" in s["reason"] for s in skipped)


def test_f806_label_policy_positions_rejects_3t_length_mismatch(monkeypatch) -> None:
    import gnubg_er
    import gnubg_hint

    _case_stub(monkeypatch, 3)
    monkeypatch.setattr(
        gnubg_er, "vectorize", lambda b, w, k, perspective=1: [0.0] * 221
    )
    monkeypatch.setattr(gnubg_hint, "map_hints", lambda hints, case: (
        [(h, i) for i, h in enumerate(hints)], []
    ))

    labeled, skipped = gd.label_policy_positions(
        _FakeReferee([0.2, 0.1, -0.1]),
        [([0] * 26, 1, [3, 4], 0, 0)],
        rollout_3t=lambda case: [0.3, 0.15],
    )
    assert labeled[0].candidate_3t is None
    assert any("uyusmuyor" in s["reason"] for s in skipped)


# ----------------------------------------------------------------------
# F8-23: yalnizca en iyi aday icin 3T
# ----------------------------------------------------------------------


def _best_only_stub(monkeypatch, n_candidates: int) -> None:
    _case_stub(monkeypatch, n_candidates)
    import gnubg_er
    import gnubg_hint

    monkeypatch.setattr(
        gnubg_er, "vectorize", lambda b, w, k, perspective=1: [0.0] * 221
    )
    monkeypatch.setattr(gnubg_hint, "map_hints", lambda hints, case: (
        [(h, i) for i, h in enumerate(hints)], []
    ))


def test_f823_best_only_labels_only_best_candidate(monkeypatch) -> None:
    _best_only_stub(monkeypatch, 3)
    labeled, skipped = gd.label_policy_positions(
        _FakeReferee([0.1, 0.3, -0.1]),
        [([0] * 26, 1, [3, 4], 0, 0)],
        rollout_3t=lambda case: [0.42],
        rollout_3t_best_only=True,
    )
    assert not skipped
    values = labeled[0].candidate_3t
    assert values is not None
    assert len(values) == 3
    assert values[1] == pytest.approx(0.42)
    assert np.isnan(values[0]) and np.isnan(values[2])


def test_f823_best_only_passes_single_afterstate(monkeypatch) -> None:
    _best_only_stub(monkeypatch, 4)
    seen = []

    def rollout(case):
        seen.append(len(case["afterStates"]))
        return [0.0]

    gd.label_policy_positions(
        _FakeReferee([0.1, 0.2, 0.3, 0.0]),
        [([0] * 26, 1, [3, 4], 0, 0)],
        rollout_3t=rollout,
        rollout_3t_best_only=True,
    )
    assert seen == [1]


def test_f823_best_only_off_labels_every_candidate(monkeypatch) -> None:
    _best_only_stub(monkeypatch, 3)
    seen = []

    def rollout(case):
        seen.append(len(case["afterStates"]))
        return [0.0] * len(case["afterStates"])

    gd.label_policy_positions(
        _FakeReferee([0.1, 0.3, -0.1]),
        [([0] * 26, 1, [3, 4], 0, 0)],
        rollout_3t=rollout,
    )
    assert seen == [3]


def test_f823_best_only_failure_records_skip(monkeypatch) -> None:
    _best_only_stub(monkeypatch, 2)

    def boom(case):
        raise RuntimeError("rollout patladi")

    labeled, skipped = gd.label_policy_positions(
        _FakeReferee([0.2, 0.1]),
        [([0] * 26, 1, [3, 4], 0, 0)],
        rollout_3t=boom,
        rollout_3t_best_only=True,
    )
    assert labeled[0].candidate_3t is None
    assert any("3T hedefi alinamadi" in s["reason"] for s in skipped)


def test_f823_best_only_value_reaches_value_target(monkeypatch) -> None:
    _best_only_stub(monkeypatch, 3)
    labeled, _ = gd.label_policy_positions(
        _FakeReferee([0.1, 0.3, -0.1]),
        [([0] * 26, 1, [3, 4], 0, 0)],
        rollout_3t=lambda case: [0.42],
        rollout_3t_best_only=True,
    )
    ds = gd.build_policy_dataset(labeled)
    assert ds.has_cand_3t()
    targets = gd._value_targets(ds, "3t")
    assert targets[0] == pytest.approx(0.42)


def test_f823_best_only_nan_elsewhere_falls_back_to_gnubg(monkeypatch) -> None:
    _best_only_stub(monkeypatch, 3)
    labeled, _ = gd.label_policy_positions(
        _FakeReferee([0.1, 0.3, -0.1]),
        [([0] * 26, 1, [3, 4], 0, 0)],
        rollout_3t=lambda case: [float("nan")],
        rollout_3t_best_only=True,
    )
    ds = gd.build_policy_dataset(labeled)
    targets = gd._value_targets(ds, "3t")
    assert targets[0] == pytest.approx(float(ds.y[0]))


def test_f823_cli_accepts_best_only_flag() -> None:
    args = gd.build_parser().parse_args(
        ["label-policy", "--out", "x.npz", "--rollout-3t-best-only"]
    )
    assert args.rollout_3t_best_only is True


def test_f823_cli_best_only_defaults_off() -> None:
    args = gd.build_parser().parse_args(["label-policy", "--out", "x.npz"])
    assert args.rollout_3t_best_only is False


# ----------------------------------------------------------------------
# CLI yuzeyi
# ----------------------------------------------------------------------


def test_f806_cli_label_policy_accepts_rollout_flags() -> None:
    args = gd.build_parser().parse_args(
        [
            "label-policy",
            "--out",
            "x.npz",
            "--rollout-3t-model",
            "m.onnx",
            "--rollout-trials",
            "21",
            "--rollout-plies",
            "2",
            "--rollout-seed",
            "5",
            "--rollout-workers",
            "2",
        ]
    )
    assert str(args.rollout_3t_model) == "m.onnx"
    assert args.rollout_trials == 21
    assert args.rollout_plies == 2
    assert args.rollout_seed == 5
    assert args.rollout_workers == 2


def test_f806_cli_train_policy_accepts_target_source() -> None:
    args = gd.build_parser().parse_args(
        [
            "train-policy",
            "--data",
            "d.npz",
            "--ckpt",
            "c.pt",
            "--out",
            "o.pt",
            "--target-source",
            "3t",
        ]
    )
    assert args.target_source == "3t"


def test_f810_cli_train_policy_defaults_to_auto_target() -> None:
    """F8-10 karari: 3T hedefi daha iyi olctu; varsayilan 'auto' (3T varsa 3T)."""
    args = gd.build_parser().parse_args(
        ["train-policy", "--data", "d.npz", "--ckpt", "c.pt", "--out", "o.pt"]
    )
    assert args.target_source == "auto"


def test_f810_train_policy_head_defaults_to_auto_target() -> None:
    """Kutuphane varsayilani CLI ile ayni olmali (ayni uretim yolu)."""
    import inspect

    sig = inspect.signature(gd.train_policy_head)
    assert sig.parameters["target_source"].default == "auto"
    sig = inspect.signature(gd.select_policy_temperature)
    assert sig.parameters["target_source"].default == "auto"


def test_f810_resolve_target_source_prefers_3t_when_available() -> None:
    ds = gd.build_policy_dataset([_position(), _position()])
    assert gd.resolve_target_source(ds, "auto") == "3t"
    assert gd.resolve_target_source(ds, "gnubg") == "gnubg"
    assert gd.resolve_target_source(ds, "3t") == "3t"


def test_f810_resolve_target_source_falls_back_to_gnubg() -> None:
    ds = gd.build_policy_dataset([])
    assert gd.resolve_target_source(ds, "auto") == "gnubg"


def test_f810_resolve_target_source_rejects_unknown() -> None:
    import pytest

    with pytest.raises(ValueError):
        gd.resolve_target_source(gd.build_policy_dataset([]), "cube")


# ----------------------------------------------------------------------
# F8-10: hedef kaynagi gercekten sutun secer
# ----------------------------------------------------------------------


def test_f810_target_source_changes_training_loss() -> None:
    """Ayni veri kumesi, iki farkli hedef sutunu -> iki farkli kayip.

    F8-10'un sorusu "3T hedefi gnubg hedefinden iyi mi?"; bu test onun
    **onkosulunu** kilitler: ``target_source`` sutunu gercekten degistiriyor,
    yani 3T kolu sessizce gnubg sutununu egitmiyor.
    """
    pytest.importorskip("torch")
    from model import build_model

    positions = []
    for _ in range(4):
        item = _position(n=3)
        # gnubg ve 3T hedefleri **kasitli olarak** zit siralama verir.
        item.candidate_equities = [0.30, 0.10, -0.20]
        item.candidate_3t = [-0.20, 0.10, 0.30]
        positions.append(item)
    ds = gd.build_policy_dataset(positions, meta={"kind": "policy"})
    assert ds.masked_candidate_rate() == pytest.approx(0.0)

    model = build_model(221, 32, 16, seed=0, output_version=2, profile="small")
    gnubg = gd.train_policy_head(
        model,
        ds,
        steps=1,
        lr=0.0,
        batch=4,
        seed=0,
        policy_temperature=0.1,
        target_source="gnubg",
    )
    t3 = gd.train_policy_head(
        model,
        ds,
        steps=1,
        lr=0.0,
        batch=4,
        seed=0,
        policy_temperature=0.1,
        target_source="3t",
    )
    assert gnubg["targetSource"] == "gnubg"
    assert t3["targetSource"] == "3t"
    assert t3["trainCe"] != pytest.approx(gnubg["trainCe"], abs=1e-6)

# ----------------------------------------------------------------------
# F8-12: deger kafasi hedefi (value_target)
# ----------------------------------------------------------------------


def test_f812_cli_train_policy_defaults_to_auto_value_target() -> None:
    """F8-12: deger kafasi hedefi de 'auto' (3T varsa 3T)."""
    args = gd.build_parser().parse_args(
        ["train-policy", "--data", "d.npz", "--ckpt", "c.pt", "--out", "o.pt"]
    )
    assert args.value_target == "auto"


def test_f812_cli_train_policy_accepts_explicit_value_target() -> None:
    args = gd.build_parser().parse_args(
        [
            "train-policy",
            "--data",
            "d.npz",
            "--ckpt",
            "c.pt",
            "--out",
            "o.pt",
            "--value-target",
            "gnubg",
        ]
    )
    assert args.value_target == "gnubg"


def test_f812_train_policy_head_defaults_to_auto_value_target() -> None:
    import inspect

    sig = inspect.signature(gd.train_policy_head)
    assert sig.parameters["value_target"].default == "auto"


def test_f812_resolve_value_target_auto_stays_gnubg() -> None:
    """F8-12: ham 3T degeri ply-parite sapmasi tasir; 'auto' gnubg'de kalir."""
    ds = gd.build_policy_dataset([_position(), _position()])
    assert gd.resolve_value_target(ds, "auto") == "gnubg"
    assert gd.resolve_value_target(ds, "gnubg") == "gnubg"
    assert gd.resolve_value_target(ds, "3t") == "3t"
    assert gd.resolve_value_target(ds, "3t-cal") == "3t-cal"


def test_f812_resolve_value_target_auto_without_3t() -> None:
    ds = gd.build_policy_dataset([_position(with_3t=False)])
    assert gd.resolve_value_target(ds, "auto") == "gnubg"


def test_f812_resolve_value_target_rejects_unknown() -> None:
    with pytest.raises(ValueError):
        gd.resolve_value_target(gd.build_policy_dataset([]), "rollout")


def test_f812_value_targets_picks_best_candidate_3t() -> None:
    """``3t`` hedefi en iyi hamlenin 3T degerini alir, pozisyonun ilk adayini degil."""
    pos = _position(n=3)
    pos.best_index = 1
    pos.candidate_3t = [0.31, 0.12, -0.18]
    ds = gd.build_policy_dataset([pos, pos])
    got = gd._value_targets(ds, "3t")
    assert got.tolist() == pytest.approx([0.12, 0.12])


def test_f812_value_targets_falls_back_on_nan() -> None:
    """3T degeri olmayan pozisyon ``dataset.y`` degerine duser (sifira degil)."""
    pos = _position(n=3)
    pos.candidate_3t = [float("nan"), 0.12, -0.18]
    ds = gd.build_policy_dataset([pos])
    got = gd._value_targets(ds, "3t")
    assert got.tolist() == pytest.approx([0.25])


def test_f812_value_targets_gnubg_is_dataset_y() -> None:
    ds = gd.build_policy_dataset([_position(), _position()])
    assert gd._value_targets(ds, "gnubg").tolist() == pytest.approx([0.25, 0.25])


def test_f812_calibrate_3t_recovers_affine_map() -> None:
    """``cand_equity = 1.0 * cand_3t + 0.25`` -> kalibrasyon bunu bulmali."""
    pos = _position(n=3)
    pos.candidate_3t = [-0.75, -0.15, 0.05]
    pos.candidate_equities = [-0.50, 0.10, 0.30]
    ds = gd.build_policy_dataset([pos, pos])
    cal = gd.calibrate_3t(ds)
    assert cal["alpha"] == pytest.approx(1.0, abs=1e-5)
    assert cal["beta"] == pytest.approx(0.25, abs=1e-5)
    assert cal["pairs"] == 6


def test_f812_calibrate_3t_identity_without_pairs() -> None:
    ds = gd.build_policy_dataset([_position(with_equity=False)])
    cal = gd.calibrate_3t(ds)
    assert cal["alpha"] == 1.0
    assert cal["beta"] == 0.0
    assert cal["pairs"] == 0


def test_f812_value_targets_3t_cal_applies_calibration() -> None:
    pos = _position(n=3)
    pos.best_index = 0
    pos.candidate_3t = [-0.75, -0.15, 0.05]
    pos.candidate_equities = [-0.50, 0.10, 0.30]
    ds = gd.build_policy_dataset([pos, pos])
    got = gd._value_targets(ds, "3t-cal")
    assert got.tolist() == pytest.approx([-0.50, -0.50], abs=1e-5)


def test_f812_value_target_changes_training_loss() -> None:
    """``value_target`` gercekten deger kaybini degistiriyor (sessiz regresyon kilidi)."""
    pytest.importorskip("torch")
    from model import build_model

    positions = []
    for _ in range(4):
        item = _position(n=3)
        item.best_equity = 0.25
        item.candidate_3t = [-0.60, 0.10, 0.30]
        positions.append(item)
    ds = gd.build_policy_dataset(positions, meta={"kind": "policy"})

    model = build_model(221, 32, 16, seed=0, output_version=2, profile="small")
    gnubg = gd.train_policy_head(
        model,
        ds,
        steps=1,
        lr=0.0,
        batch=4,
        seed=0,
        policy_temperature=0.1,
        value_target="gnubg",
    )
    t3 = gd.train_policy_head(
        model,
        ds,
        steps=1,
        lr=0.0,
        batch=4,
        seed=0,
        policy_temperature=0.1,
        value_target="3t",
    )
    assert gnubg["valueTarget"] == "gnubg"
    assert t3["valueTarget"] == "3t"
    assert t3["trainValueMse"] != pytest.approx(gnubg["trainValueMse"], abs=1e-6)



# ----------------------------------------------------------------------
# F8-34: deger kafasinin listwise siralama terimi
# ----------------------------------------------------------------------


def _cand_dataset(n_positions: int = 4, n_cand: int = 3):
    positions = []
    for _ in range(n_positions):
        item = _position(n=n_cand)
        item.best_equity = 0.25
        positions.append(item)
    return gd.build_policy_dataset(positions, meta={"kind": "policy"})


def test_f834_listwise_defaults_off() -> None:
    """Varsayilan 0 -- eski davranis birebir korunur."""
    import inspect

    sig = inspect.signature(gd.train_policy_head)
    assert sig.parameters["value_listwise_weight"].default == 0.0
    assert (
        sig.parameters["value_listwise_temperature"].default
        == gd.DEFAULT_VALUE_LISTWISE_TEMPERATURE
    )


def test_f834_cli_exposes_listwise_flags() -> None:
    parser = gd.build_parser()
    args = parser.parse_args(
        [
            "train-policy",
            "--data",
            "d.npz",
            "--ckpt",
            "c.pt",
            "--out",
            "o.pt",
            "--value-listwise-weight",
            "0.5",
            "--value-listwise-temperature",
            "0.1",
        ]
    )
    assert args.value_listwise_weight == pytest.approx(0.5)
    assert args.value_listwise_temperature == pytest.approx(0.1)


def test_f834_cli_listwise_defaults_off() -> None:
    parser = gd.build_parser()
    args = parser.parse_args(
        ["train-policy", "--data", "d.npz", "--ckpt", "c.pt", "--out", "o.pt"]
    )
    assert args.value_listwise_weight == 0.0
    assert args.value_listwise_temperature == pytest.approx(
        gd.DEFAULT_VALUE_LISTWISE_TEMPERATURE
    )


def test_f834_listwise_changes_training_loss() -> None:
    """Terim gercekten kaybi degistiriyor (sessiz regresyon kilidi)."""
    pytest.importorskip("torch")
    from model import build_model

    ds = _cand_dataset()
    model = build_model(221, 32, 16, seed=0, output_version=2, profile="small")
    plain = gd.train_policy_head(
        model,
        ds,
        steps=1,
        lr=0.0,
        batch=4,
        seed=0,
        value_target="cand",
    )
    with_list = gd.train_policy_head(
        model,
        ds,
        steps=1,
        lr=0.0,
        batch=4,
        seed=0,
        value_target="cand",
        value_listwise_weight=1.0,
    )
    assert with_list["lastLoss"] != pytest.approx(plain["lastLoss"], abs=1e-6)


def test_f834_listwise_ignored_without_cand_target() -> None:
    """``cand`` disinda hedefte terim sessizce atlanir (kayip degismez)."""
    pytest.importorskip("torch")
    from model import build_model

    ds = _cand_dataset()
    model = build_model(221, 32, 16, seed=0, output_version=2, profile="small")
    plain = gd.train_policy_head(
        model, ds, steps=1, lr=0.0, batch=4, seed=0, value_target="gnubg"
    )
    with_list = gd.train_policy_head(
        model,
        ds,
        steps=1,
        lr=0.0,
        batch=4,
        seed=0,
        value_target="gnubg",
        value_listwise_weight=1.0,
    )
    assert with_list["lastLoss"] == pytest.approx(plain["lastLoss"], abs=1e-6)


def test_f834_listwise_temperature_matters() -> None:
    """Sicaklik kaybi degistiriyor -- yani terim gercekten sicakliga bagli."""
    pytest.importorskip("torch")
    from model import build_model

    ds = _cand_dataset()
    model = build_model(221, 32, 16, seed=0, output_version=2, profile="small")
    cold = gd.train_policy_head(
        model,
        ds,
        steps=1,
        lr=0.0,
        batch=4,
        seed=0,
        value_target="cand",
        value_listwise_weight=1.0,
        value_listwise_temperature=0.01,
    )
    warm = gd.train_policy_head(
        model,
        ds,
        steps=1,
        lr=0.0,
        batch=4,
        seed=0,
        value_target="cand",
        value_listwise_weight=1.0,
        value_listwise_temperature=1.0,
    )
    assert cold["lastLoss"] != pytest.approx(warm["lastLoss"], abs=1e-6)


def test_f834_phase_experts_forwards_listwise() -> None:
    """``phase_experts.train_expert`` terimi ``train_policy_head``'e gecirir."""
    import inspect

    import phase_experts

    sig = inspect.signature(phase_experts.train_expert)
    assert sig.parameters["value_listwise_weight"].default == 0.0
    assert sig.parameters["value_listwise_temperature"].default == pytest.approx(0.05)