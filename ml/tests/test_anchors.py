"""F8-25: capa (anchor) yukleyicisi ve karistirma testleri."""

from __future__ import annotations

import numpy as np
import pytest

import anchors
import train_v2
from replay import PolicySample

VECTOR_SIZE = 221
PROB_COUNT = 6


def _write_npz(path, *, n_pos=4, cands=(3, 1, 2, 4), nan_dist=(1,)):
    """Kucuk, gecerli bir ``all.npz`` yazar."""
    offsets = np.zeros((n_pos + 1,), dtype=np.int64)
    for i, c in enumerate(cands):
        offsets[i + 1] = offsets[i] + c
    m = int(offsets[-1])
    x = np.arange(m * VECTOR_SIZE, dtype=np.float32).reshape(m, VECTOR_SIZE) / 1000.0
    best = np.zeros((n_pos,), dtype=np.int32)
    y = np.zeros((n_pos,), dtype=np.float32)
    dist = np.tile(np.array([0.4, 0.1, 0.0, 0.4, 0.1, 0.0], dtype=np.float32), (n_pos, 1))
    for i in nan_dist:
        dist[i] = np.nan
    cand_equity = np.full((m,), np.nan, dtype=np.float32)
    for i, c in enumerate(cands):
        s = int(offsets[i])
        cand_equity[s:s + c] = np.linspace(0.0, -0.2 * (c - 1), c, dtype=np.float32)
    np.savez(
        path,
        x=x,
        offsets=offsets,
        best=best,
        y=y,
        dist=dist,
        cand_equity=cand_equity,
    )
    return path


def test_load_anchor_npz_missing_file(tmp_path):
    with pytest.raises(anchors.AnchorError):
        anchors.load_anchor_npz(tmp_path / "yok.npz")


def test_load_anchor_npz_reads_schema(tmp_path):
    p = _write_npz(tmp_path / "a.npz")
    d = anchors.load_anchor_npz(p)
    assert d.positions == 4
    assert d.candidates == 10
    assert d.x.shape == (10, VECTOR_SIZE)
    assert d.dist.shape == (4, PROB_COUNT)


def test_load_anchor_npz_rejects_bad_offsets(tmp_path):
    p = _write_npz(tmp_path / "a.npz")
    with np.load(p, allow_pickle=False) as d:
        payload = {k: d[k] for k in d.files}
    payload["offsets"] = payload["offsets"] + 1
    bad = tmp_path / "bad.npz"
    np.savez(bad, **payload)
    with pytest.raises(anchors.AnchorError):
        anchors.load_anchor_npz(bad)


def test_build_anchor_samples_skips_nan_dist(tmp_path):
    p = _write_npz(tmp_path / "a.npz", nan_dist=(1,))
    a = anchors.build_anchor_samples(anchors.load_anchor_npz(p))
    assert a.report["positions_used"] == 4
    assert a.report["value_samples"] == 3
    assert a.report["value_skipped"] == 1
    assert a.value_x.shape == (3, VECTOR_SIZE)
    assert a.value_y.shape == (3, PROB_COUNT)
    assert np.all(np.isfinite(a.value_y))


def test_build_anchor_samples_policy_target(tmp_path):
    p = _write_npz(tmp_path / "a.npz", nan_dist=())
    a = anchors.build_anchor_samples(anchors.load_anchor_npz(p), temperature=0.05)
    # 1 adayli pozisyon politika ornegine girmez.
    assert a.report["policy_samples"] == 3
    assert a.report["policy_skipped"] == 1
    for s in a.policy:
        assert s.vectors.shape[0] == s.q.shape[0] == s.target.shape[0]
        assert s.vectors.shape[0] >= 2
        assert abs(float(s.target.sum()) - 1.0) < 1e-5
        assert np.all(np.isfinite(s.q))
        # Hedef, q'nun en buyugu ile ayni yerde tepe yapar.
        assert int(np.argmax(s.target)) == int(np.argmax(s.q))


def test_build_anchor_samples_margin_and_best(tmp_path):
    p = _write_npz(tmp_path / "a.npz", nan_dist=())
    a = anchors.build_anchor_samples(anchors.load_anchor_npz(p))
    # 1 adayli pozisyonun marji yoktur.
    assert np.isnan(a.value_margin[1])
    assert np.all(np.isfinite(np.delete(a.value_margin, 1)))
    assert np.all(np.isfinite(a.value_best_equity))


def test_build_anchor_samples_max_positions_is_deterministic(tmp_path):
    p = _write_npz(tmp_path / "a.npz", n_pos=50, cands=tuple([2] * 50), nan_dist=())
    d = anchors.load_anchor_npz(p)
    a1 = anchors.build_anchor_samples(d, max_positions=10, seed=7)
    a2 = anchors.build_anchor_samples(d, max_positions=10, seed=7)
    assert a1.report["positions_used"] == 10
    assert np.array_equal(a1.value_x, a2.value_x)


def _value_samples(n):
    return train_v2.ExclusiveSamples(
        x=np.zeros((n, VECTOR_SIZE), dtype=np.float32),
        y=np.zeros((n, PROB_COUNT), dtype=np.float32),
        game_index=np.zeros((n,), dtype=np.int32),
        decision_index=np.zeros((n,), dtype=np.int32),
        margin=np.zeros((n,), dtype=np.float64),
        best_equity=np.zeros((n,), dtype=np.float64),
    )


def _policy_samples(n):
    return [
        PolicySample(
            vectors=np.zeros((2, VECTOR_SIZE), dtype=np.float32),
            target=np.array([0.5, 0.5], dtype=np.float32),
            q=np.array([0.0, 0.0], dtype=np.float32),
        )
        for _ in range(n)
    ]


def test_mix_anchors_zero_fraction_is_noop():
    rng = np.random.default_rng(0)
    v = _value_samples(100)
    p = _policy_samples(100)
    out_v, out_p, rep = train_v2._mix_anchors(
        v, p, _value_samples(50), _policy_samples(50), 0.0, rng
    )
    assert out_v is v
    assert len(out_p) == 100
    assert rep["value_share"] == 0.0


def test_mix_anchors_honours_fraction():
    rng = np.random.default_rng(0)
    out_v, out_p, rep = train_v2._mix_anchors(
        _value_samples(100000),
        _policy_samples(100000),
        _value_samples(50000),
        _policy_samples(50000),
        0.2,
        rng,
    )
    assert abs(rep["value_share"] - 0.2) < 1e-6
    assert abs(rep["policy_share"] - 0.2) < 1e-6
    # TD havuzu kucultulemez (100k), bu yuzden capa sayisi kisilir: 25k.
    assert rep["value_td_used"] == 100000.0
    assert len(out_v) == 125000
    assert len(out_p) == 125000


def test_mix_anchors_reports_shortfall_when_pool_is_small():
    rng = np.random.default_rng(0)
    out_v, _out_p, rep = train_v2._mix_anchors(
        _value_samples(200000),
        _policy_samples(200000),
        _value_samples(100),
        _policy_samples(100),
        0.5,
        rng,
    )
    # Taban (20000) korunur, capa havuzu yetersizdir: pay hedefin altinda kalir.
    assert rep["value_td_used"] == float(train_v2._ANCHOR_TD_FLOOR)
    assert rep["value_share"] < 0.5
    assert len(out_v) == train_v2._ANCHOR_TD_FLOOR + 100


def test_subsample_value_keeps_equity_target():
    rng = np.random.default_rng(0)
    v = _value_samples(100)
    v.equity_target = np.arange(100, dtype=np.float32)
    out = train_v2.subsample_value(v, 10, rng)
    assert out.equity_target is not None
    assert out.equity_target.shape == (10,)
