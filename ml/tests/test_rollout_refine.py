"""F8-05: ``ml/rollout_refine.py`` (3T kesik rollout) testleri.

Testler **ag ve gnubg kullanmaz**: sahte bir skorer (vektorun pip noronundan
deterministik deger) ve gercek ``reference_gen`` hamle ureteci kullanilir.
Boylece testler saniyeler icinde kosar ve CPU'yu mesgul etmez.
"""

from __future__ import annotations

import math
from collections import Counter

import pytest

import gnubg_er
import rollout_refine as rr
from tools import reference_gen as refgen


class _FakeScorer:
    """Vektorun toplamindan deterministik deger uretir (ag yok).

    `ACTIVE_PIP` noronu sabit 1,0 oldugu icin kullanilmaz; vektor toplami
    pozisyona gore degisir ve varyans olcumunu anlamli kilar.
    """

    def __init__(self, scale: float = 1.0) -> None:
        self.scale = scale
        self.calls = 0

    def values(self, vectors):
        self.calls += 1
        return [self.scale * (0.5 - sum(v) / 100.0) for v in vectors]


def _start():
    return list(refgen.START_BOARD), 1, 0, 0


def _bar_closed_white():
    """Beyaz bar'da, alti giris hanesi de kapali -> beyaz oynayamaz."""
    name, board, turn, dice, wo, bo = refgen.handcrafted()[0]
    assert name == "bar-closed-white"
    assert refgen.legal_after_states(board, turn, dice, wo, bo)[0] == 0
    return list(board)


# ----------------------------------------------------------------------
# Zar dizileri
# ----------------------------------------------------------------------


def test_f805_dice_sequences_deterministic() -> None:
    """Ayni tohum ayni dizileri verir (kosular arasi karsilastirma sarti)."""
    a = rr.dice_sequences(42, 3, 7)
    b = rr.dice_sequences(42, 3, 7)
    assert a == b
    assert len(a) == 42
    assert all(len(seq) == 3 for seq in a)


def test_f805_dice_sequences_seed_changes_sequence() -> None:
    assert rr.dice_sequences(42, 2, 7) != rr.dice_sequences(42, 2, 8)


def test_f805_stratified_covers_each_roll_equally() -> None:
    """Tabakalama: her 21'lik blokta her zar tam bir kez gecer."""
    seqs = rr.dice_sequences(42, 1, 11, stratify=True)
    counts = Counter(seq[0] for seq in seqs)
    assert set(counts) == set(rr.DICE_ROLLS)
    assert set(counts.values()) == {2}


def test_f805_stratified_every_half_move_is_balanced() -> None:
    """Tabakalama her yarim hamle icin ayri uygulanir."""
    seqs = rr.dice_sequences(21, 3, 5, stratify=True)
    for position in range(3):
        counts = Counter(seq[position] for seq in seqs)
        assert set(counts.values()) == {1}


def test_f805_unstratified_is_not_balanced() -> None:
    """Duz ornekleme dengeli degildir (tabakalama ile fark buradan gelir)."""
    seqs = rr.dice_sequences(42, 1, 11, stratify=False)
    counts = Counter(seq[0] for seq in seqs)
    assert len(set(counts.values())) > 1


def test_f805_antithetic_doubles_and_complements() -> None:
    seqs = rr.dice_sequences(21, 2, 3, stratify=True, antithetic=True)
    assert len(seqs) == 42
    for index in range(21):
        base = seqs[index]
        mirror = seqs[index + 21]
        assert mirror == tuple(rr._complement(roll) for roll in base)


def test_f805_complement_is_involution() -> None:
    for roll in rr.DICE_ROLLS:
        assert rr._complement(rr._complement(roll)) == roll
        assert rr._complement(roll) in rr.DICE_ROLLS


def test_f805_dice_sequences_rejects_bad_arguments() -> None:
    with pytest.raises(rr.RolloutError):
        rr.dice_sequences(0, 1)
    with pytest.raises(rr.RolloutError):
        rr.dice_sequences(1, 0)


# ----------------------------------------------------------------------
# Tek dizi oynanisi
# ----------------------------------------------------------------------


def test_f805_terminal_position_returns_exact_value() -> None:
    """Beyaz 15 tas topladiysa deger kesindir, aga sorulmaz."""
    board, turn, wo, bo = _start()
    scorer = _FakeScorer()
    # Rakip 1 tas topladi -> mars degil, tek oyun: deger tam 1,0.
    value, terminal = rr.play_sequence(
        scorer, board, turn, 15, 1, [(3, 4)], leaf_value=lambda *a: 99.0
    )
    assert terminal is True
    assert value == pytest.approx(1.0)
    assert scorer.calls == 0


def test_f805_dance_flips_turn_and_sign() -> None:
    """Oynayamayan taraf sirayi atlar; yaprak degeri ters isaretle doner."""
    board = _bar_closed_white()
    seen: list[tuple[int, int, int, int]] = []

    def leaf(b, w, k, t):
        seen.append((w, k, t, len(b)))
        return 0.25

    value, terminal = rr.play_sequence(
        _FakeScorer(), board, 1, 0, 0, [(3, 5)], leaf_value=leaf
    )
    assert terminal is False
    assert value == pytest.approx(-0.25)
    assert seen and seen[0][2] == -1


def test_f805_leaf_value_override_is_used() -> None:
    board, turn, wo, bo = _start()
    calls: list[int] = []

    def leaf(b, w, k, t):
        calls.append(t)
        return 0.1

    value, terminal = rr.play_sequence(
        _FakeScorer(), board, turn, wo, bo, [(6, 6)], leaf_value=leaf
    )
    assert terminal is False
    assert calls == [-1]
    assert value == pytest.approx(-0.1)


def test_f805_play_sequence_uses_value_head_argmax() -> None:
    """Hamle secimi deger kafasinin argmax'idir: skorer cagrilir."""
    board, turn, wo, bo = _start()
    scorer = _FakeScorer()
    rr.play_sequence(scorer, board, turn, wo, bo, [(3, 1)], leaf_value=lambda *a: 0.0)
    assert scorer.calls >= 1


# ----------------------------------------------------------------------
# Toplama ve CRN
# ----------------------------------------------------------------------


def test_f805_rollout_value_matches_sequence_mean() -> None:
    board, turn, wo, bo = _start()
    cfg = rr.RolloutConfig(trials=6, truncate_plies=1, seed=4, antithetic=False)
    values = rr.sequence_values(_FakeScorer(), board, turn, wo, bo, cfg)
    result = rr.rollout_value(_FakeScorer(), board, turn, wo, bo, cfg)
    assert result.sequences == 6
    assert result.value == pytest.approx(math.fsum(values) / len(values))
    assert result.terminal_leaves + result.truncated_leaves == 6


def test_f805_workers_do_not_change_result() -> None:
    """Is parcacigi sayisi sonucu degistirmez (determinizm sarti)."""
    board, turn, wo, bo = _start()
    one = rr.RolloutConfig(trials=6, truncate_plies=1, seed=9, workers=1)
    many = rr.RolloutConfig(trials=6, truncate_plies=1, seed=9, workers=3)
    a = rr.sequence_values(_FakeScorer(), board, turn, wo, bo, one)
    b = rr.sequence_values(_FakeScorer(), board, turn, wo, bo, many)
    assert a == b


def test_f805_refine_candidates_uses_common_sequences() -> None:
    """CRN: ayni iki aday ayni degeri alir (gurultu adaylar arasinda silinir)."""
    board, turn, wo, bo = _start()
    _steps, states = refgen.legal_after_states(board, turn, [3, 1], wo, bo)
    ordered = sorted(states)
    case = {
        "turn": turn,
        "afterStates": [
            {"board": list(ordered[0][0]), "whiteOff": ordered[0][1], "blackOff": ordered[0][2]},
            {"board": list(ordered[0][0]), "whiteOff": ordered[0][1], "blackOff": ordered[0][2]},
        ],
    }
    cfg = rr.RolloutConfig(trials=4, truncate_plies=1, seed=2, antithetic=False)
    results = rr.refine_candidates(_FakeScorer(), case, cfg)
    assert len(results) == 2
    assert results[0].value == pytest.approx(results[1].value)


def test_f805_refine_candidates_negates_opponent_value() -> None:
    """Aday degeri rakibin bakisindan hesaplanir; kok isareti cevrilir."""
    board, turn, wo, bo = _start()
    _steps, states = refgen.legal_after_states(board, turn, [3, 1], wo, bo)
    ordered = sorted(states)
    after = ordered[0]
    case = {
        "turn": turn,
        "afterStates": [
            {"board": list(after[0]), "whiteOff": after[1], "blackOff": after[2]}
        ],
    }
    cfg = rr.RolloutConfig(trials=4, truncate_plies=1, seed=2, antithetic=False)
    result = rr.refine_candidates(_FakeScorer(), case, cfg)[0]
    opponent = rr.rollout_value(
        _FakeScorer(), list(after[0]), -turn, after[1], after[2], cfg
    )
    assert result.value == pytest.approx(-opponent.value)


# ----------------------------------------------------------------------
# Varyans indirgeme
# ----------------------------------------------------------------------


def test_f805_efficiency_is_inverse_variance_times_count() -> None:
    assert rr._efficiency([1.0, 1.0, 1.0]) == float("inf")
    assert rr._efficiency([1.0]) == 0.0
    assert rr._efficiency([0.0, 2.0]) == pytest.approx(1.0 / (1.0 * 2))


def test_f805_variance_report_structure() -> None:
    board, turn, wo, bo = _start()
    report = rr.variance_report(
        _FakeScorer(), board, turn, wo, bo, trials=21, truncate_plies=1
    )
    assert report["rolloutVersion"] == rr.ROLLOUT_VERSION
    variants = report["variants"]
    assert set(variants) == {"plain", "stratified", "stratified+antithetic"}
    assert variants["plain"]["sequences"] == 21
    assert variants["stratified"]["sequences"] == 21
    assert variants["stratified+antithetic"]["sequences"] == 42
    assert variants["plain"]["reduction"] == pytest.approx(1.0)


def test_f805_antithetic_does_not_improve_efficiency() -> None:
    """Olculen bulgu: antitetik cift birim maliyet basina bilgiyi dusurur.

    ``7 - d`` baska bir hamle secer; getiri zarda antisimetrik olmadigi icin
    ciftler birbirini goturmez, dizi sayisi ise ikiye katlanir.
    """
    board, turn, wo, bo = _start()
    report = rr.variance_report(
        _FakeScorer(), board, turn, wo, bo, trials=21, truncate_plies=1
    )
    variants = report["variants"]
    assert variants["stratified+antithetic"]["sequences"] == 42
    assert variants["stratified+antithetic"]["reduction"] < 1.0


def test_f805_variance_report_means_agree() -> None:
    """Uc varyant da ayni buyuklugu tahmin eder (yanlilik yok)."""
    board, turn, wo, bo = _start()
    report = rr.variance_report(
        _FakeScorer(), board, turn, wo, bo, trials=21, truncate_plies=1
    )
    means = [row["mean"] for row in report["variants"].values()]
    assert max(means) - min(means) < 0.5


# ----------------------------------------------------------------------
# Yapilandirma, sonuc, CLI
# ----------------------------------------------------------------------


def test_f805_config_validation() -> None:
    with pytest.raises(rr.RolloutError):
        rr.RolloutConfig(trials=0).validate()
    with pytest.raises(rr.RolloutError):
        rr.RolloutConfig(truncate_plies=0).validate()
    with pytest.raises(rr.RolloutError):
        rr.RolloutConfig(workers=0).validate()


def test_f809_batched_matches_serial_exactly() -> None:
    """Kilitli adimda oynanis, dizi-dizi oynanisle **bit-bazinda** ayni olmali."""
    scorer = _FakeScorer()
    board = list(refgen.START_BOARD)
    seqs = rr.dice_sequences(6, 3, 11, stratify=True, antithetic=False)

    serial = [
        rr.play_sequence(scorer, board, 1, 0, 0, seq)[0] for seq in seqs
    ]
    batched = [
        p[0]
        for p in rr.play_sequences_batched(scorer, board, 1, 0, 0, seqs)
    ]
    assert batched == serial

    flags_serial = [
        rr.play_sequence(scorer, board, 1, 0, 0, seq)[1] for seq in seqs
    ]
    flags_batched = [
        p[1]
        for p in rr.play_sequences_batched(scorer, board, 1, 0, 0, seqs)
    ]
    assert flags_batched == flags_serial


def test_f809_batched_config_does_not_change_result() -> None:
    """``batched`` yalnizca maliyeti degistirir, degeri degil."""
    scorer = _FakeScorer()
    board = list(refgen.START_BOARD)
    on = rr.RolloutConfig(trials=6, truncate_plies=2, seed=5, batched=True)
    off = rr.RolloutConfig(trials=6, truncate_plies=2, seed=5, batched=False)
    a = rr.rollout_value(scorer, board, 1, 0, 0, on)
    b = rr.rollout_value(scorer, board, 1, 0, 0, off)
    assert a.value == b.value
    assert a.terminal_leaves == b.terminal_leaves
    assert a.truncated_leaves == b.truncated_leaves


def test_f809_batched_uses_far_fewer_scorer_calls() -> None:
    """Skorer cagri sayisi ``trials * plies`` degil ``plies`` mertebesinde."""
    scorer = _FakeScorer()
    board = list(refgen.START_BOARD)
    seqs = rr.dice_sequences(21, 3, 3, stratify=True, antithetic=False)

    scorer.calls = 0
    rr.play_sequences_batched(scorer, board, 1, 0, 0, seqs)
    batched_calls = scorer.calls

    scorer.calls = 0
    for seq in seqs:
        rr.play_sequence(scorer, board, 1, 0, 0, seq)
    serial_calls = scorer.calls

    # 3 yarim hamle + 1 yaprak partisi.
    assert batched_calls <= 4
    assert serial_calls >= 21
    assert batched_calls * 5 < serial_calls


def test_f809_batched_handles_empty_and_short_sequences() -> None:
    scorer = _FakeScorer()
    board = list(refgen.START_BOARD)
    assert rr.play_sequences_batched(scorer, board, 1, 0, 0, []) == []
    # Farkli uzunlukta diziler: kisa olan yaprak asamasina duser.
    seqs = [((3, 1), (2, 2)), ((6, 5),)]
    out = rr.play_sequences_batched(scorer, board, 1, 0, 0, seqs)
    assert len(out) == 2
    assert all(isinstance(v, float) for v, _ in out)

def test_f805_config_to_dict_keys() -> None:
    payload = rr.RolloutConfig().to_dict()
    assert payload["trials"] == rr.DEFAULT_TRIALS
    assert payload["truncatePlies"] == rr.DEFAULT_TRUNCATE_PLIES
    assert payload["stratify"] is True
    # Antitetik cift olcumle reddedildi (bkz. modul docstring'i).
    assert payload["antithetic"] is False


def test_f805_result_to_dict_keys() -> None:
    result = rr.RolloutResult(
        value=0.1234567, sequences=4, std_error=0.01, terminal_leaves=1, truncated_leaves=3
    )
    payload = result.to_dict()
    assert payload["value"] == pytest.approx(0.123457)
    assert payload["terminalLeaves"] == 1
    assert payload["truncatedLeaves"] == 3
    assert payload["config"]["trials"] == rr.DEFAULT_TRIALS


def test_f805_parser_accepts_both_subcommands() -> None:
    parser = rr.build_parser()
    for command in ("targets", "variance"):
        args = parser.parse_args(
            [command, "--model", "m.onnx", "--positions", "p.json", "--trials", "21"]
        )
        assert args.command == command
        assert args.trials == 21
        assert args.truncate_plies == rr.DEFAULT_TRUNCATE_PLIES


def test_f805_parser_requires_subcommand() -> None:
    with pytest.raises(SystemExit):
        rr.build_parser().parse_args([])

# ----------------------------------------------------------------------
# F8-12: yaprak sira-avantaji (tempo) duzeltmesi
# ----------------------------------------------------------------------


def test_f812_config_defaults_to_zero_tempo() -> None:
    assert rr.RolloutConfig().tempo == 0.0


def test_f812_config_to_dict_reports_tempo() -> None:
    payload = rr.RolloutConfig(tempo=0.25).to_dict()
    assert payload["tempo"] == pytest.approx(0.25)


def test_f812_tempo_shifts_leaf_value_by_sign() -> None:
    """``tempo`` yaprak degerine **kok bakisindan** eklenir.

    Yaprakta sirada olan oyuncu ply-paritesine gore degistigi icin duzeltme
    isaret cevrimiyle birlikte uygulanir: tek ply'de kok oyuncusu sirada
    degildir (``-tempo``), cift ply'de siradadir (``+tempo``).
    """
    board, turn, wo, bo = _start()
    scorer = _FakeScorer()
    one = [(3, 1)]
    two = [(3, 1), (2, 5)]
    d1 = rr.play_sequence(scorer, board, turn, wo, bo, one, tempo=0.4)[0] - (
        rr.play_sequence(scorer, board, turn, wo, bo, one)[0]
    )
    d2 = rr.play_sequence(scorer, board, turn, wo, bo, two, tempo=0.4)[0] - (
        rr.play_sequence(scorer, board, turn, wo, bo, two)[0]
    )
    assert d1 == pytest.approx(-0.4, abs=1e-9)
    assert d2 == pytest.approx(0.4, abs=1e-9)


def test_f812_tempo_reaches_batched_path() -> None:
    """Partili yol (varsayilan) da tempo'yu uygulamali; iki yol ayni kalmali."""
    board, turn, wo, bo = _start()
    seqs = [[(3, 1), (2, 5)], [(6, 6), (1, 2)]]
    scorer = _FakeScorer()
    batched = rr.play_sequences_batched(
        scorer, board, turn, wo, bo, seqs, tempo=0.3
    )
    serial = [
        rr.play_sequence(scorer, board, turn, wo, bo, seq, tempo=0.3) for seq in seqs
    ]
    for got, want in zip(batched, serial):
        assert got[0] == pytest.approx(want[0], abs=1e-9)
        assert got[1] == want[1]


def test_f812_sequence_values_honours_config_tempo() -> None:
    board, turn, wo, bo = _start()
    seqs = [[(3, 1), (2, 5)]]
    scorer = _FakeScorer()
    plain = rr.sequence_values(
        scorer, board, turn, wo, bo, rr.RolloutConfig(trials=1, truncate_plies=2, seed=1),
        sequences=seqs,
    )
    shifted = rr.sequence_values(
        scorer,
        board,
        turn,
        wo,
        bo,
        rr.RolloutConfig(trials=1, truncate_plies=2, seed=1, tempo=0.5),
        sequences=seqs,
    )
    assert shifted[0] - plain[0] == pytest.approx(0.5, abs=1e-9)


def test_f812_estimate_tempo_requires_cases() -> None:
    with pytest.raises(rr.RolloutError):
        rr.estimate_tempo(_FakeScorer(), [])


def test_f812_estimate_tempo_returns_parity_half_difference() -> None:
    """``tempo = (mean(T2) - mean(T3)) / 2``; sozlesme raporlanan anahtarlarla kilitli."""
    board, turn, wo, bo = _start()
    case = {
        "turn": turn,
        "afterStates": [{"board": board, "whiteOff": wo, "blackOff": bo}],
    }
    est = rr.estimate_tempo(_FakeScorer(), [case], trials=2, seed=1)
    assert set(est) == {"tempo", "meanEven", "meanOdd", "samples", "trials", "seed"}
    assert est["samples"] == 1
    assert est["tempo"] == pytest.approx((est["meanEven"] - est["meanOdd"]) / 2.0)

