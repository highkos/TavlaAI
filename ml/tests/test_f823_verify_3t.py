"""F8-23 Kol A 3T etiket dogrulayicisinin testleri."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

import f823_verify_3t as ver
import gnubg_distill as gd


def _dataset(counts, best, cand_3t, *, y=None):
    """Kucuk bir ``PolicyDataset`` kurar (aday sayilari ``counts``)."""
    counts = list(counts)
    offsets = np.zeros(len(counts) + 1, dtype=np.int64)
    np.cumsum(counts, out=offsets[1:])
    total = int(offsets[-1])
    return gd.PolicyDataset(
        x=np.zeros((total, 3), dtype=np.float32),
        offsets=offsets,
        best=np.asarray(best, dtype=np.int32),
        y=np.asarray(y if y is not None else [0.0] * len(counts), dtype=np.float32),
        meta={},
        cand_3t=np.asarray(cand_3t, dtype=np.float32),
    )


def _best_only(counts, values):
    """Her pozisyonun best adayina deger, digerlerine nan koyar."""
    out = []
    for n, v in zip(counts, values):
        out.extend([np.nan] * n)
    return out


# --- verify ----------------------------------------------------------------


def test_verify_accepts_clean_best_only():
    counts = [3, 2, 4]
    cand = [np.nan, 0.1, np.nan, 0.2, np.nan, np.nan, np.nan, np.nan, 0.3]
    report = ver.verify(_dataset(counts, [1, 0, 3], cand))
    assert report["ok"] is True
    assert report["bestOnly"] is True
    assert report["positionsWith3t"] == 3
    assert report["positionsMissing3t"] == 0
    assert report["strayFinite"] == 0
    assert report["totalFinite"] == 3
    assert report["candidates"] == 9


def test_verify_flags_missing_best_value():
    counts = [2, 2]
    cand = [np.nan, np.nan, np.nan, 0.5]
    report = ver.verify(_dataset(counts, [0, 1], cand))
    assert report["ok"] is False
    assert report["positionsMissing3t"] == 1
    assert report["positionsWith3t"] == 1


def test_verify_flags_stray_finite_value():
    counts = [3]
    cand = [0.1, 0.2, np.nan]
    report = ver.verify(_dataset(counts, [0], cand))
    assert report["ok"] is False
    assert report["bestOnly"] is False
    assert report["strayFinite"] == 1


def test_verify_flags_best_out_of_range():
    counts = [2]
    cand = [0.1, np.nan]
    report = ver.verify(_dataset(counts, [5], cand))
    assert report["ok"] is False
    assert report["bestOutOfRange"] == 1


def test_verify_flags_negative_best():
    counts = [2]
    cand = [0.1, np.nan]
    report = ver.verify(_dataset(counts, [-1], cand))
    assert report["ok"] is False
    assert report["bestOutOfRange"] == 1


def test_verify_rejects_empty_dataset():
    ds = _dataset([], [], [])
    with pytest.raises(ver.VerifyError):
        ver.verify(ds)


def test_verify_rejects_dataset_without_cand_3t():
    ds = gd.PolicyDataset(
        x=np.zeros((2, 3), dtype=np.float32),
        offsets=np.asarray([0, 2], dtype=np.int64),
        best=np.asarray([0], dtype=np.int32),
        y=np.asarray([0.0], dtype=np.float32),
        meta={},
    )
    with pytest.raises(ver.VerifyError):
        ver.verify(ds)


def test_verify_rejects_best_length_mismatch():
    ds = _dataset([2, 2], [0], [0.1, np.nan, 0.2, np.nan])
    with pytest.raises(ver.VerifyError):
        ver.verify(ds)


def test_verify_rejects_cand_length_mismatch():
    ds = _dataset([2, 2], [0, 0], [0.1, np.nan])
    with pytest.raises(ver.VerifyError):
        ver.verify(ds)


def test_best_out_of_range_mask():
    best = np.asarray([0, 1, 2, -1], dtype=np.int64)
    counts = np.asarray([2, 2, 2, 2], dtype=np.int64)
    assert ver.best_out_of_range(best, counts).tolist() == [False, False, True, True]


# --- CLI -------------------------------------------------------------------


def test_cli_defaults():
    args = ver.build_parser().parse_args(["--data", "x.npz"])
    assert args.data == Path("x.npz")
    assert args.json is None
    assert args.quiet is False


def test_cli_writes_json_and_returns_zero(tmp_path):
    counts = [2, 2]
    cand = [0.1, np.nan, np.nan, 0.2]
    ds = _dataset(counts, [0, 1], cand)
    data = tmp_path / "d.npz"
    gd.save_policy_dataset(ds, data)
    out = tmp_path / "sub" / "r.json"
    assert ver.main(["--data", str(data), "--json", str(out), "--quiet"]) == 0
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["ok"] is True
    assert report["positions"] == 2


def test_cli_returns_one_when_not_ok(tmp_path):
    ds = _dataset([2], [0], [np.nan, np.nan])
    data = tmp_path / "d.npz"
    gd.save_policy_dataset(ds, data)
    assert ver.main(["--data", str(data), "--quiet"]) == 1


def test_cli_returns_two_when_missing(tmp_path):
    assert ver.main(["--data", str(tmp_path / "nope.npz"), "--quiet"]) == 2


def test_cli_returns_two_when_no_cand_3t(tmp_path):
    ds = gd.PolicyDataset(
        x=np.zeros((2, 3), dtype=np.float32),
        offsets=np.asarray([0, 2], dtype=np.int64),
        best=np.asarray([0], dtype=np.int32),
        y=np.asarray([0.0], dtype=np.float32),
        meta={},
    )
    data = tmp_path / "d.npz"
    gd.save_policy_dataset(ds, data)
    assert ver.main(["--data", str(data), "--quiet"]) == 2


def test_module_is_ascii():
    text = Path(ver.__file__).read_text(encoding="utf-8")
    text.encode("ascii")
