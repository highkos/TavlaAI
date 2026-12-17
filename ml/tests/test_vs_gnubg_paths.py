"""K5: ``vs_gnubg`` oyun yollari (Test 284-286).

K5 "politika-argmax **ve** deger-0-ply oyununun ppg'sini olc" diyor. ``value``
yolu ``er_paths.PLAY_PATHS`` icinde vardi ama ``vs_gnubg.OUR_PATHS`` icinde
yoktu, yani ER'si olculuyor ama ppg'si olculemiyordu. Bu testler iki listenin
ayni kaldigini ve dagitim tablosunun her yolu dogru fonksiyona bagladigini
kilitler.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ML = HERE.parent
if str(ML) not in sys.path:
    sys.path.insert(0, str(ML))

import er_paths  # noqa: E402
import vs_gnubg  # noqa: E402


def test_284_vs_gnubg_paths_match_er_paths():
    """Her ER yolu ppg'de de olculebilmeli (K5: value yolu dahil).

    F8-50.24: ``ensemble`` yalnizca ppg yoludur -- ER karsiligi
    ``er_score.py``/``ensemble_er.py`` tarafindan hesaplanir.
    """
    assert set(er_paths.PLAY_PATHS) <= set(vs_gnubg.OUR_PATHS)
    assert "value" in vs_gnubg.OUR_PATHS
    assert "policy" in vs_gnubg.OUR_PATHS
    assert "search1" in vs_gnubg.OUR_PATHS
    assert "ensemble" in vs_gnubg.OUR_PATHS
    assert set(vs_gnubg.OUR_PATHS) - set(er_paths.PLAY_PATHS) == {"ensemble"}


def test_285_vs_gnubg_chooser_dispatch(monkeypatch):
    """Her yol kendi ``er_paths`` fonksiyonuna baglanir; karismaz."""
    calls: list[str] = []

    def fake_policy(scorer, case):
        calls.append("policy")
        return 0

    def fake_value(scorer, case):
        calls.append("value")
        return 1

    def fake_search1(scorer, case):
        calls.append("search1")
        return (2, 0)

    def fake_ensemble(scorers, case):
        calls.append("ensemble")
        return 3

    monkeypatch.setattr(er_paths, "choose_policy", fake_policy)
    monkeypatch.setattr(er_paths, "choose_value", fake_value)
    monkeypatch.setattr(er_paths, "choose_search1", fake_search1)
    monkeypatch.setattr(er_paths, "choose_ensemble", fake_ensemble)

    case = {"turn": 1, "afterStates": []}
    scorers = [object(), object()]
    assert vs_gnubg._our_chooser(scorers, "policy")(case) == 0
    assert vs_gnubg._our_chooser(scorers, "value")(case) == 1
    assert vs_gnubg._our_chooser(scorers, "search1")(case) == 2
    assert vs_gnubg._our_chooser(scorers, "ensemble")(case) == 3
    assert calls == ["policy", "value", "search1", "ensemble"]


def test_286_vs_gnubg_chooser_rejects_unknown():
    """Bilinmeyen yol sessizce dusmez (Kural 6)."""
    with pytest.raises(vs_gnubg.MatchError):
        vs_gnubg._our_chooser([object()], "value2")

def test_287_choose_ensemble_averages_logits(monkeypatch):
    """F8-50.24: topluluk aday basina **ortalama** logit alir, cogunluk degil.

    Iki model ters yonde siralarsa ortalama esit olur ve ilk aday kazanir;
    tek bir modelin baskin logiti ortalamayi belirler.
    """
    class FakeScorer:
        def __init__(self, logits):
            self._logits = logits

        def logits(self, vectors):
            return list(self._logits)

    monkeypatch.setattr(er_paths, "_vectors_for", lambda states, turn: [[0.0]] * len(states))
    case = {
        "turn": 1,
        "afterStates": [
            {"board": [], "whiteOff": 0, "blackOff": 0},
            {"board": [], "whiteOff": 0, "blackOff": 0},
        ],
    }
    a = FakeScorer([1.0, 0.0])
    b = FakeScorer([0.0, 1.0])
    assert er_paths.choose_ensemble([a, b], case) == 0
    c = FakeScorer([0.0, 5.0])
    assert er_paths.choose_ensemble([a, c], case) == 1
