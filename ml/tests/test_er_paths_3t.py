"""F8-06: 3T rollout'un **cikarim** yoluna baglanmasi testleri.

``ml/er_paths.py`` 3T'yi ``search3t`` oynanis yolu olarak olcuyor. Testler
**ag ve gnubg kullanmaz**: sahte skorer + gercek ``reference_gen`` hamle
uretici. Vaka olarak 2 adayli bir bearoff pozisyonu secilir; 3T pahali
oldugu icin testler kucuk butceyle kosar.
"""

from __future__ import annotations

import pytest

import er_paths
import rollout_refine as rr
from tools import reference_gen as refgen


class _FakeScorer:
    """Vektor toplamindan deterministik deger (ag yok)."""

    def __init__(self, scale: float = 1.0) -> None:
        self.scale = scale
        self.calls = 0

    def values(self, vectors):
        self.calls += 1
        return [self.scale * (0.5 - sum(v) / 100.0) for v in vectors]


def _case() -> dict:
    """2 adayli bearoff pozisyonu (``bearoff-exact-black``)."""
    name, board, turn, dice, wo, bo = refgen.handcrafted()[7]
    assert name == "bearoff-exact-black"
    _max_steps, states = refgen.legal_after_states(board, turn, dice, wo, bo)
    ordered = sorted(states)
    assert len(ordered) == 2
    return {
        "name": name,
        "turn": int(turn),
        "dice": list(dice),
        "afterStates": [
            {"board": list(b), "whiteOff": int(w), "blackOff": int(k)}
            for (b, w, k) in ordered
        ],
    }


def _config(trials: int = 21, plies: int = 1) -> rr.RolloutConfig:
    """Kucuk butce: testler saniyeler icinde kossun (3T pahali)."""
    return rr.RolloutConfig(trials=trials, truncate_plies=plies, seed=7)


# ----------------------------------------------------------------------
# Kayit: varsayilan kume **degismedi**
# ----------------------------------------------------------------------


def test_f806_search3t_is_not_in_default_paths() -> None:
    """3T pahali oldugu icin varsayilan olcume **girmez** (karsilastirilabilirlik)."""
    assert "search3t" not in er_paths.PLAY_PATHS
    assert "search3t" in er_paths.PLAY_PATHS_EXTENDED
    assert er_paths.PLAY_PATHS_EXTENDED[: len(er_paths.PLAY_PATHS)] == er_paths.PLAY_PATHS


def test_f806_every_path_has_a_label() -> None:
    for path in er_paths.PLAY_PATHS_EXTENDED:
        assert path in er_paths.PATH_LABELS


# ----------------------------------------------------------------------
# Degerler
# ----------------------------------------------------------------------


def test_f806_search3t_values_one_per_candidate() -> None:
    case = _case()
    values, terminal = er_paths.search3t_values(_FakeScorer(), case, _config())
    assert len(values) == len(case["afterStates"])
    assert terminal == 0
    assert all(isinstance(v, float) for v in values)


def test_f806_search3t_values_deterministic() -> None:
    """Ayni tohum ayni degerleri verir (CRN + sabit toplama sirasi)."""
    case = _case()
    a, _ = er_paths.search3t_values(_FakeScorer(), case, _config())
    b, _ = er_paths.search3t_values(_FakeScorer(), case, _config())
    assert a == b


def test_f806_stratified_value_stable_across_trial_counts() -> None:
    """Tabakalama: 21'in kati dizi sayisi ayni ortalamayi verir.

    Deterministik (dallanmasiz) bir bearoff pozisyonunda her 21'lik blok her
    zari tam bir kez gorur; bu yuzden 21 ve 42 dizi **ayni** degeri verir.
    Bu, tabakalamanin istenen ozelligidir (varyans indirgeme).
    """
    case = _case()
    a, _ = er_paths.search3t_values(_FakeScorer(), case, _config(21))
    b, _ = er_paths.search3t_values(_FakeScorer(), case, _config(42))
    assert a == b


def test_f806_truncate_plies_changes_value() -> None:
    """Yarim hamle sayisi degeri degistirir (yaprak farkli yerde)."""
    case = _case()
    a, _ = er_paths.search3t_values(_FakeScorer(), case, _config(21, 1))
    b, _ = er_paths.search3t_values(_FakeScorer(), case, _config(21, 2))
    assert a != b


def test_f806_choose_search3t_is_argmax() -> None:
    case = _case()
    values, _ = er_paths.search3t_values(_FakeScorer(), case, _config())
    chosen, terminal = er_paths.choose_search3t(_FakeScorer(), case, _config())
    assert chosen == max(range(len(values)), key=lambda i: values[i])
    assert terminal == 0


def test_f806_terminal_candidate_uses_exact_value() -> None:
    """Bitis adayi deger kafasindan degil **oyun kuralindan** gelir."""
    # Beyaz tum taslari toplamis, siyah 1 tas eksik -> tek oyun (1 puan).
    board = [0] * 26
    board[0] = 1  # siyah bar'da tek tas
    case = {
        "name": "terminal",
        "turn": 1,
        "afterStates": [
            {"board": list(board), "whiteOff": 15, "blackOff": 14},
            {"board": list(refgen.START_BOARD), "whiteOff": 0, "blackOff": 0},
        ],
    }
    values, terminal = er_paths.search3t_values(_FakeScorer(), case, _config())
    assert terminal == 1
    # Beyaz kazandi, siyah 1 tas eksik -> tek oyun; kok bakisi +1.
    assert values[0] == pytest.approx(1.0)


# ----------------------------------------------------------------------
# Raporlama: 3T olculdugunde tabloda **gorunur**
# ----------------------------------------------------------------------


def _path_row(mean: float) -> dict:
    return {
        "path": "x",
        "label": "x",
        "count": 10,
        "mean": mean,
        "median": mean,
        "maximum": mean,
        "exactMatchRate": 0.5,
        "sigma": 0.1,
        "sigmaCiLow": 0.05,
        "sigmaCiHigh": 0.2,
        "ciLow": mean - 0.1,
        "ciHigh": mean + 0.1,
        "standardError": 0.01,
        "phaseMeans": {"contact": mean},
        "phaseCounts": {"contact": 10},
        "weightedMean": mean,
        "terminalCandidates": 0,
        "sourceMeans": {"corpus": mean},
        "sourceCounts": {"corpus": 10},
    }


def _report(paths) -> dict:
    return {
        "model": "m.onnx",
        "referee": {"command": "eval", "column": "2", "plies": 2, "prob": "equity"},
        "caseCount": 10,
        "paths": {p: _path_row(-0.01 * (i + 1)) for i, p in enumerate(paths)},
    }


def test_f806_report_paths_keeps_canonical_order() -> None:
    report = _report(["search3t", "policy", "search1"])
    assert er_paths._report_paths(report) == ["policy", "search1", "search3t"]


def test_f806_markdown_renders_search3t() -> None:
    """Regresyon: ``build_markdown`` yalnizca ``PLAY_PATHS`` uzerinde dolasiyordu.

    ``search3t`` olculdugunde tabloda **sessizce gorunmuyordu**; bu, olcumu
    yapip raporu eksik okumak demekti.
    """
    text = er_paths.build_markdown(_report(["policy", "search1", "search3t"]))
    assert text.count("`search3t`") >= 3  # ana tablo + faz + kaynak kirilimi


def test_f806_markdown_omits_unmeasured_paths() -> None:
    text = er_paths.build_markdown(_report(["policy"]))
    assert "`search1`" not in text
    assert "`search3t`" not in text


# ----------------------------------------------------------------------
# measure_paths sozlesmesi
# ----------------------------------------------------------------------


def test_f806_measure_paths_rejects_unknown_path() -> None:
    with pytest.raises(ValueError, match="bilinmeyen yol"):
        er_paths.measure_paths("m.onnx", [], gnubg="gnubg", paths=("policy", "nope"))