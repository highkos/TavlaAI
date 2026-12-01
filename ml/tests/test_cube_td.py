"""Test F8-11: kup aginin TD dongusune baglanmasi.

`ml/cube_td.py` kup agini gercek oyun sonuclarina baglar: deger agi + kup agiyla
para oyunu oynanir, her kup karari kaydedilir ve TD(lambda) hedefi gerceklesen
puanlardan geriye dogru kurulur.

Bu dosya oyun uretimini **torch modeli yuklemeden** dogrular: sahte skorer ve
sahte kup agi kullanilir.
"""

from __future__ import annotations

import random

import pytest

import cube_net
import cube_td


# ----------------------------------------------------------------------
# Sahte skorer / kup agi
# ----------------------------------------------------------------------


class _FakeScorer:
    """Her aday icin sabit deger; argmax ilk adayi secer."""

    def __init__(self, value: float = 0.0) -> None:
        self.value = value
        self.calls = 0

    def values(self, vectors):
        self.calls += 1
        return [self.value] * len(vectors)


class _FakeCube:
    """Torch modulu gibi davranan sahte kup agi.

    ``no_double`` / ``double_take`` sabit; ``double_take`` buyukse ag surekli
    ciftlemek ister (max_cube testinde kullanilir).
    """

    def __init__(self, no_double: float = -1.0, double_take: float = 5.0) -> None:
        self.no_double = no_double
        self.double_take = double_take
        self.calls = 0

    def eval(self):
        return self

    def __call__(self, x):
        import torch

        self.calls += 1
        rows = [[self.no_double, self.double_take] for _ in range(int(x.shape[0]))]
        return torch.tensor(rows, dtype=torch.float32)


def _decision(ply, turn, equity, action="noDouble", cube_value=1, cube_owner=0):
    return cube_td.CubeDecision(
        ply=ply,
        turn=turn,
        vector=[0.0] * 221,
        cube_value=cube_value,
        cube_owner=cube_owner,
        action=action,
        no_double=equity,
        double_take=equity,
        equity=equity,
    )


# ----------------------------------------------------------------------
# TD hedefleri
# ----------------------------------------------------------------------


def test_cube_td_targets_lambda_one_is_terminal():
    game = cube_td.CubeGame(
        decisions=[
            _decision(0, 1, 0.5),
            _decision(1, -1, -0.3),
            _decision(2, 1, 0.8),
        ],
        terminal_points=2.0,
    )
    targets = cube_td.cube_td_targets(game, lam=1.0)
    assert targets == pytest.approx([2.0, -2.0, 2.0])


def test_cube_td_targets_lambda_half_matches_hand_computation():
    game = cube_td.CubeGame(
        decisions=[
            _decision(0, 1, 0.5),
            _decision(1, -1, -0.3),
            _decision(2, 1, 0.8),
        ],
        terminal_points=2.0,
    )
    # Beyaz bakisi V = [0.5, 0.3, 0.8]; G[2]=2.0
    # G[1] = 0.5*0.8 + 0.5*2.0 = 1.4 ; G[0] = 0.5*0.3 + 0.5*1.4 = 0.85
    targets = cube_td.cube_td_targets(game, lam=0.5)
    assert targets == pytest.approx([0.85, -1.4, 2.0])


def test_cube_td_targets_single_decision_is_terminal():
    game = cube_td.CubeGame(decisions=[_decision(0, -1, 0.1)], terminal_points=-1.5)
    assert cube_td.cube_td_targets(game, lam=0.7) == pytest.approx([1.5])


def test_cube_td_targets_empty_game():
    assert cube_td.cube_td_targets(cube_td.CubeGame(), lam=0.7) == []


def test_cube_td_targets_reject_aborted():
    game = cube_td.CubeGame(decisions=[_decision(0, 1, 0.0)], aborted=True)
    with pytest.raises(cube_td.CubeTdError):
        cube_td.cube_td_targets(game, lam=0.7)


def test_cube_td_targets_reject_bad_lambda():
    game = cube_td.CubeGame(decisions=[_decision(0, 1, 0.0)], terminal_points=1.0)
    with pytest.raises(cube_td.CubeTdError):
        cube_td.cube_td_targets(game, lam=1.5)


# ----------------------------------------------------------------------
# Ornekler
# ----------------------------------------------------------------------


def test_build_td_samples_skips_double_pass():
    game = cube_td.CubeGame(
        decisions=[
            _decision(0, 1, 0.5),
            _decision(1, -1, 0.2, action="doublePass"),
            _decision(2, 1, 0.8),
        ],
        terminal_points=1.0,
    )
    samples = cube_td.build_td_samples([game], lam=1.0)
    assert len(samples) == 2
    assert [s.action for s in samples] == ["noDouble", "noDouble"]


def test_build_td_samples_skips_aborted_games():
    ok = cube_td.CubeGame(decisions=[_decision(0, 1, 0.0)], terminal_points=1.0)
    bad = cube_td.CubeGame(decisions=[_decision(0, 1, 0.0)], aborted=True)
    assert len(cube_td.build_td_samples([ok, bad], lam=1.0)) == 1


def test_build_td_samples_keeps_double_take():
    game = cube_td.CubeGame(
        decisions=[_decision(0, 1, 0.5, action="doubleTake", cube_value=2)],
        terminal_points=2.0,
    )
    samples = cube_td.build_td_samples([game], lam=1.0)
    assert len(samples) == 1
    assert samples[0].action == "doubleTake"
    assert samples[0].cube_value == 2


# ----------------------------------------------------------------------
# Oyun
# ----------------------------------------------------------------------


def test_play_cube_game_respects_max_cube():
    """Ag surekli ciftlemek istese de kup ``max_cube``'u gecmez."""
    game = cube_td.play_cube_game(
        _FakeScorer(), _FakeCube(), random.Random(1), max_plies=200, max_cube=4
    )
    assert not game.aborted
    assert all(d.cube_value <= 4 for d in game.decisions)


def test_play_cube_game_owner_cannot_double():
    """Kupu **sahibi olmayan** oyuncu ciftler; sahibi ciftleyemez."""
    game = cube_td.play_cube_game(
        _FakeScorer(), _FakeCube(), random.Random(3), max_plies=200, max_cube=8
    )
    for decision in game.decisions:
        if decision.cube_owner != 0:
            assert decision.cube_owner != decision.turn


def test_play_cube_game_terminal_is_normalized():
    """``terminal_points`` kup degerine gore normalize (puan / cubeValue)."""
    game = cube_td.play_cube_game(
        _FakeScorer(), _FakeCube(no_double=1.0, double_take=-1.0), random.Random(5),
        max_plies=400,
    )
    assert not game.aborted
    assert abs(game.terminal_points) in (1.0, 2.0, 3.0)


def test_play_cube_game_aborts_at_max_plies():
    game = cube_td.play_cube_game(
        _FakeScorer(), _FakeCube(no_double=1.0, double_take=-1.0), random.Random(7),
        max_plies=1,
    )
    assert game.aborted
    assert game.terminal_points == 0.0


def test_summarize_games_counts():
    games = [
        cube_td.CubeGame(decisions=[_decision(0, 1, 0.0)], terminal_points=1.0, plies=10),
        cube_td.CubeGame(decisions=[], aborted=True, plies=5),
    ]
    summary = cube_td.summarize_games(games)
    assert summary["games"] == 2
    assert summary["aborted"] == 1
    assert summary["decisions"] == 1
    assert summary["meanPlies"] == 10.0


# ----------------------------------------------------------------------
# Egitim
# ----------------------------------------------------------------------


def test_train_cube_td_reduces_loss():
    torch = pytest.importorskip("torch")
    samples = [
        cube_td.CubeTdSample(
            vector=[0.01 * i] * 221,
            target=0.5,
            action="noDouble",
            cube_value=1,
            no_double=0.0,
            double_take=0.0,
        )
        for i in range(32)
    ]
    net, report = cube_td.train_cube_td(
        samples, steps=60, lr=1e-2, batch=16, seed=0, quiet=True
    )
    assert report["samples"] == 32
    assert report["lastLoss"] < report["firstLoss"]
    assert report["params"] > 0


def test_train_cube_td_requires_samples():
    with pytest.raises(cube_td.CubeTdError):
        cube_td.train_cube_td([], steps=1)


def _anchor_samples(count=32, target=0.5):
    return [
        cube_td.CubeTdSample(
            vector=[0.01 * i] * 221,
            target=target,
            action="noDouble",
            cube_value=1,
            no_double=0.0,
            double_take=0.0,
        )
        for i in range(count)
    ]


def test_train_cube_td_anchor_holds_net_near_init():
    """Yuksek ankraj agirligi agi baslangic ciktisina yakin tutar."""
    torch = pytest.importorskip("torch")
    samples = _anchor_samples()
    init = cube_net.build_cube_net(seed=7)
    init.eval()
    x = torch.tensor([s.vector for s in samples], dtype=torch.float32)
    with torch.no_grad():
        before = init(x).clone()

    loose, _ = cube_td.train_cube_td(
        samples, init=init, steps=60, lr=1e-2, batch=16, seed=0,
        anchor_weight=0.0, quiet=True,
    )
    tight, report = cube_td.train_cube_td(
        samples, init=init, steps=60, lr=1e-2, batch=16, seed=0,
        anchor_weight=100.0, quiet=True,
    )
    assert report["anchorWeight"] == 100.0
    with torch.no_grad():
        loose_delta = float((loose(x) - before).abs().max())
        tight_delta = float((tight(x) - before).abs().max())
    assert tight_delta < loose_delta


def test_train_cube_td_anchor_ignored_without_init():
    """``init`` yoksa ankraj kurulmaz (karsilastirilacak ag yok)."""
    _, report = cube_td.train_cube_td(
        _anchor_samples(), steps=5, lr=1e-2, batch=8, seed=0,
        anchor_weight=5.0, quiet=True,
    )
    assert report["anchorWeight"] == 5.0
    assert report["lastLoss"] is not None


# ----------------------------------------------------------------------
# F8-11: decide normalize birim
# ----------------------------------------------------------------------


def test_decide_default_is_normalized_cube():
    """``decide`` varsayilan birimi ``NORMALIZED_CUBE`` (1,0)."""
    assert cube_net.NORMALIZED_CUBE == 1.0
    decision = cube_net.decide([0.0, 0.5])
    assert decision["doublePass"] == pytest.approx(1.0)


def test_decide_take_uses_normalized_unit():
    """Rakip ancak ``doubleTake < 1,0`` ise kabul eder (normalize birim)."""
    assert cube_net.decide([0.0, 0.5])["shouldTake"] is True
    assert cube_net.decide([0.0, 1.5])["shouldTake"] is False


def test_decide_double_uses_normalized_unit():
    """``min(1,0, doubleTake) > noDouble`` -- kup degeri degil, birim."""
    assert cube_net.decide([0.0, 0.5])["shouldDouble"] is True
    assert cube_net.decide([0.9, 0.5])["shouldDouble"] is False
