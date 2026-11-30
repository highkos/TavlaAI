"""F8-07: ``ml/corpus_prep.py`` testleri.

Korpus hazirligi per-Net dosya duzeni uretmeli; manifest ``all.npz``'e isaret
ederse ``load_sl_corpus`` ayrimi sessizce atlar (F8-04'te yasandi).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ML_DIR = Path(__file__).resolve().parents[1]
if str(ML_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DIR))

import corpus_prep  # noqa: E402
import gnubg_distill as gd  # noqa: E402


def _dataset(n_contact: int = 3, n_race: int = 2, cands: int = 2) -> gd.PolicyDataset:
    n = n_contact + n_race
    rows = n * cands
    x = np.zeros((rows, 221), dtype=np.float32)
    offsets = np.arange(0, rows + 1, cands, dtype=np.int64)
    for i in range(n):
        x[offsets[i] : offsets[i + 1], gd.SL_CONTACT_NEURON] = (
            1.0 if i < n_contact else 0.0
        )
    return gd.PolicyDataset(
        x=x,
        offsets=offsets,
        best=np.zeros(n, dtype=np.int32),
        y=np.zeros(n, dtype=np.float32),
    )


def test_prepare_corpus_writes_per_net_files(tmp_path: Path) -> None:
    src = tmp_path / "policy_x.npz"
    gd.save_policy_dataset(_dataset(3, 2), src)
    out = tmp_path / "corpus"
    m = corpus_prep.prepare_corpus(src, out, note="n", epochs=2)

    assert (out / "contact.npz").is_file()
    assert (out / "race.npz").is_file()
    assert m["nets"]["contact"]["data"] == "contact.npz"
    assert m["nets"]["race"]["data"] == "race.npz"
    assert m["counts"] == {"total": 5, "contact": 3, "race": 2}
    assert m["nets"]["contact"]["epochs"] == 2
    assert m["nets"]["race"]["epochs"] == 2


def test_prepare_corpus_manifest_does_not_point_at_all_npz(tmp_path: Path) -> None:
    """F8-07 regresyonu: manifest ``all.npz``'e isaret etmemeli."""
    src = tmp_path / "policy_x.npz"
    gd.save_policy_dataset(_dataset(3, 2), src)
    out = tmp_path / "corpus"
    corpus_prep.prepare_corpus(src, out)
    raw = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    for name, entry in raw["nets"].items():
        assert entry["data"] != "all.npz", name


def test_prepare_corpus_roundtrips_through_load_sl_corpus(tmp_path: Path) -> None:
    """Uretilen duzen ``load_sl_corpus``'ta **ayrilmis** sayilari vermeli."""
    src = tmp_path / "policy_x.npz"
    gd.save_policy_dataset(_dataset(3, 2), src)
    out = tmp_path / "corpus"
    corpus_prep.prepare_corpus(src, out)

    datasets, manifest = gd.load_sl_corpus(out)
    assert len(datasets["contact"]) == 3
    assert len(datasets["race"]) == 2
    assert "duplicateData" not in manifest


def test_prepare_corpus_missing_source(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        corpus_prep.prepare_corpus(tmp_path / "yok.npz", tmp_path / "out")


def test_prepare_corpus_skips_empty_net(tmp_path: Path) -> None:
    """Yalniz yaris varsa temas Net'i manifeste **girmez** (bos kume yazilmaz)."""
    src = tmp_path / "policy_x.npz"
    gd.save_policy_dataset(_dataset(0, 2), src)
    m = corpus_prep.prepare_corpus(src, tmp_path / "out")
    assert set(m["nets"]) == {"race"}
    assert m["counts"]["contact"] == 0


def test_prepare_corpus_rejects_empty_corpus(tmp_path: Path) -> None:
    src = tmp_path / "policy_x.npz"
    gd.save_policy_dataset(_dataset(0, 0), src)
    with pytest.raises(ValueError):
        corpus_prep.prepare_corpus(src, tmp_path / "out")


def test_prepare_corpus_cli(tmp_path: Path, capsys) -> None:
    src = tmp_path / "policy_x.npz"
    gd.save_policy_dataset(_dataset(3, 2), src)
    out = tmp_path / "corpus"
    rc = corpus_prep.main(["--src", str(src), "--out-dir", str(out), "--note", "n"])
    assert rc == 0
    assert "temas=3 yaris=2" in capsys.readouterr().out