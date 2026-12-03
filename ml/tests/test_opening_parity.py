"""F8-14: bgsage oyun-plani siniflandiricisinin parite testleri.

``ml/opening_plan.py`` Mark Higgins'in ``bgsage`` deposundaki
(MPL-2.0, ``cpp/src/encoding.cpp``) ``classify_game_plan`` ailesinin portudur.
Bu dosya portu **iki bagimsiz yoldan** dogrular:

1. **Altin degerler** -- bgsage'in kendi baslangic tahtasi ve onun bilinen
   siniflandirmasi.
2. **Bagimsiz referans gerceklestirme** -- C++ kaynagindan birebir yazilmis,
   optimize edilmemis bir transkripsiyon; rastgele tahtalarda port ile
   karsilastirilir. Bu, port sirasinda yapilan bir yazim hatasini yakalar.
"""

from __future__ import annotations

import random

import pytest

import opening_plan as P
from tools import reference_gen as refgen

#: bgsage ``cpp/src/encoding.cpp`` icindeki ``STARTING_BOARD`` (aynen).
BGSAGE_STARTING_BOARD = [
    0, -2, 0, 0, 0, 0, 5, 0, 3, 0, 0, 0, -5, 5, 0, 0, 0, -3, 0, -5, 0, 0, 0, 0, 2, 0,
]


# ----------------------------------------------------------------------
# Bagimsiz referans gerceklestirme (C++ kaynagindan birebir)
# ----------------------------------------------------------------------


def _ref_pip_counts(b):
    pip1 = 0
    pip2 = 0
    for i in range(1, 25):
        if b[i] > 0:
            pip1 += i * b[i]
        elif b[i] < 0:
            pip2 -= (25 - i) * b[i]
    pip1 += 25 * b[25]
    pip2 += 25 * b[0]
    return pip1, pip2


def _ref_player_borne_off(b):
    n = b[25]
    for i in range(1, 25):
        if b[i] > 0:
            n += b[i]
    return 15 - n


def _ref_opponent_borne_off(b):
    n = b[0]
    for i in range(1, 25):
        if b[i] < 0:
            n -= b[i]
    return 15 - n


def _ref_is_race(b):
    if b[0] > 0 or b[25] > 0:
        return False
    max1 = 0
    for i in range(24, 0, -1):
        if b[i] > 0:
            max1 = i
            break
    min2 = 25
    for i in range(1, 25):
        if b[i] < 0:
            min2 = i
            break
    return max1 <= min2


def _ref_is_crashed(b):
    outfield_p1 = 0
    for i in range(7, 19):
        if b[i] > 0:
            outfield_p1 += b[i]
    opp_side_p1 = b[25]
    for i in range(19, 25):
        if b[i] > 0:
            opp_side_p1 += b[i]
    if outfield_p1 == 0 and opp_side_p1 > 0 and b[6] <= 0:
        return True

    outfield_p2 = 0
    for i in range(7, 19):
        if b[i] < 0:
            outfield_p2 -= b[i]
    opp_side_p2 = b[0]
    for i in range(1, 7):
        if b[i] < 0:
            opp_side_p2 -= b[i]
    if outfield_p2 == 0 and opp_side_p2 > 0 and b[19] >= 0:
        return True
    return False


def _ref_contact_plan(b, player_pips, opponent_pips):
    """``cpp/src/encoding.cpp::classify_contact_game_plan`` birebir transkripsiyonu."""
    n_opp_back = b[0]
    for i in range(1, 7):
        if b[i] < 0:
            n_opp_back -= b[i]

    if n_opp_back == 0:
        if player_pips < opponent_pips:
            return "racing"
        n_player_back = 0
        for i in range(19, 25):
            if b[i] > 0:
                n_player_back += b[i]
        n_player_back += b[25]
        if n_player_back > 1:
            return "anchoring"
        n_player_borne = _ref_player_borne_off(b)
        n_opp_borne = _ref_opponent_borne_off(b)
        n_opp_offside = b[0]
        for i in range(1, 14):
            if b[i] < 0:
                n_opp_offside -= b[i]
        if n_opp_borne > n_player_borne and n_opp_offside == 0:
            return "attacking"
        return "racing"

    if player_pips < opponent_pips:
        n_out = 0
        for i in range(7, 13):
            if b[i] > 0:
                n_out += b[i]
        n_rest = 0
        for i in range(13, 25):
            if b[i] > 0:
                n_rest += b[i]
        n_rest += b[25]
        if n_rest == 0 and n_out < 4:
            return "racing"

        n_zone = 0
        for i in range(1, 13):
            if b[i] > 0:
                n_zone += b[i]

        if n_zone >= 8:
            n_opp_anchors = 0
            for i in range(1, 7):
                if b[i] < -1:
                    n_opp_anchors += 1
            if n_opp_anchors >= 2:
                return "racing"
            if b[0] > 0:
                return "attacking"
            opp_blot_pnt = -1
            for i in range(1, 7):
                if b[i] == -1:
                    opp_blot_pnt = i
                    break
            if opp_blot_pnt >= 0:
                above = False
                for i in range(opp_blot_pnt + 1, 7):
                    if b[i] > 0:
                        above = True
                        break
                return "attacking" if above else "racing"
            n_player_back = 0
            for i in range(19, 25):
                if b[i] > 0:
                    n_player_back += b[i]
            n_player_back += b[25]
            if n_player_back < 2:
                opp_max = 0 if b[0] > 0 else -1
                for i in range(1, 6):
                    if b[i] < 0:
                        opp_max = i
                if opp_max != -1:
                    max_prime = 0
                    n_prime = 0
                    for i in range(opp_max + 1, 12):
                        if b[i] > 1:
                            n_prime += 1
                            if n_prime > max_prime:
                                max_prime = n_prime
                        else:
                            n_prime = 0
                    if max_prime >= 3:
                        return "priming"
                return "racing"
            return "attacking"
        return "racing"

    # player_pips >= opponent_pips
    n_player_borne = _ref_player_borne_off(b)
    n_opp_borne = _ref_opponent_borne_off(b)
    n_player_offside = b[25]
    for i in range(13, 25):
        if b[i] > 0:
            n_player_offside += b[i]
    n_opp_offside = b[0]
    for i in range(1, 14):
        if b[i] < 0:
            n_opp_offside -= b[i]

    if n_player_borne > n_opp_borne and n_player_offside == 0:
        return "racing"

    n_home_anchors = 0
    for i in range(1, 7):
        if b[i] > 1:
            n_home_anchors += 1

    has_deep_point = False
    for i in range(1, 4):
        if b[i] >= 2:
            has_deep_point = True
            break

    has_gap = False
    for i in range(4, 7):
        if b[i] <= 0:
            has_gap = True
            break

    total = player_pips + opponent_pips
    pip_diff_ratio = 2.0 * (player_pips - opponent_pips) / total if total > 0 else 0.0

    if n_home_anchors < 4 and has_deep_point and has_gap:
        if pip_diff_ratio <= 0.1:
            return "attacking"
        n_player_back = 0
        for i in range(19, 25):
            if b[i] > 0:
                n_player_back += b[i]
        n_player_back += b[25]
        return "racing" if n_player_back < 2 else "anchoring"

    opp_has_high_anchor = False
    for i in range(4, 7):
        if b[i] <= -2:
            opp_has_high_anchor = True
            break

    if opp_has_high_anchor:
        n_player_back = 0
        for i in range(19, 25):
            if b[i] > 0:
                n_player_back += b[i]
        n_player_back += b[25]
        if n_player_back >= 2:
            return "anchoring"
        n_opp_blots = 1 if b[0] > 0 else 0
        for i in range(1, 13):
            if b[i] == -1:
                n_opp_blots += 1
        if n_opp_blots > 0 and pip_diff_ratio <= 0.1:
            return "attacking"
        return "racing"

    n_primers = 0
    for i in range(4, 13):
        if b[i] >= 1:
            n_primers += 1
    n_primers_bar = 0
    for i in range(5, 9):
        if b[i] >= 1:
            n_primers_bar += 1

    if n_primers >= 4 or n_primers_bar >= 3:
        return "priming"

    n_opp_blots = 1 if b[0] > 0 else 0
    for i in range(1, 13):
        if b[i] == -1:
            n_opp_blots += 1

    if n_opp_blots > 0 and pip_diff_ratio <= 0.1:
        return "attacking"

    n_player_back = 0
    for i in range(19, 25):
        if b[i] > 0:
            n_player_back += b[i]
    n_player_back += b[25]

    return "anchoring" if n_player_back >= 2 else "priming"


def _ref_classify(b):
    if _ref_is_race(b):
        return "purerace"
    pip1, pip2 = _ref_pip_counts(b)
    return _ref_contact_plan(b, pip1, pip2)


# ----------------------------------------------------------------------
# Altin degerler
# ----------------------------------------------------------------------


def test_start_board_conversion_matches_bgsage():
    """``to_plan_board`` bgsage'in ``STARTING_BOARD``'ini **aynen** uretmeli."""
    for turn in (1, -1):
        assert P.to_plan_board(refgen.START_BOARD, turn) == BGSAGE_STARTING_BOARD


def test_start_position_is_anchoring_pair_15():
    """Baslangic pozisyonu bgsage'de ``anchoring``/``anchoring``, cift 15."""
    plan, opponent = P.classify_pair(refgen.START_BOARD, 1)
    assert plan == "anchoring"
    assert opponent == "anchoring"
    assert P.pair_index(plan, opponent) == 15


def test_plan_rank_order_matches_bgsage():
    """bgsage ``game_plan_name`` sirasi: racing, attacking, priming, anchoring."""
    assert [P.plan_rank(p) for p in ("racing", "attacking", "priming", "anchoring")] == [
        1, 2, 3, 4,
    ]
    # ``purerace`` bir temas plani degildir; bgsage de rank vermez.
    with pytest.raises(P.OpeningPlanError):
        P.plan_rank("purerace")


def test_plans_tuple_matches_bgsage_enum():
    assert P.PLANS == ("purerace", "racing", "attacking", "priming", "anchoring")
    assert P.CONTACT_PLANS == ("racing", "attacking", "priming", "anchoring")
    assert P.NUM_CONTACT_PAIRS == 16
    assert P.PURERACE_PAIR == -1


# ----------------------------------------------------------------------
# Referans gerceklestirme ile capraz kontrol
# ----------------------------------------------------------------------


def _random_plan_board(rng: random.Random) -> list[int]:
    """Rastgele ama **gecerli** bir plan tahtasi uretir (15'e 15 pul)."""
    for _ in range(200):
        board = [0] * 26
        remaining = 15
        while remaining > 0:
            point = rng.randint(1, 24)
            take = rng.randint(1, remaining)
            board[point] += take
            remaining -= take
        remaining = 15
        while remaining > 0:
            point = rng.randint(1, 24)
            take = rng.randint(1, remaining)
            board[point] -= take
            remaining -= take
        if rng.random() < 0.15:
            board[0] = rng.randint(1, 2)
            board[0] = -board[0]
        if rng.random() < 0.15:
            board[25] = rng.randint(1, 2)
        if sum(v for v in board if v > 0) + board[25] == 15 and (
            -sum(v for v in board if v < 0) - board[0] == 15
        ):
            return board
    raise AssertionError("gecerli tahta uretilemedi")


def test_classifier_matches_reference_on_random_boards():
    rng = random.Random(20260101)
    seen = set()
    for _ in range(400):
        board = _random_plan_board(rng)
        expected = _ref_classify(board)
        actual = P.classify_plan_board(board)
        assert actual == expected, (board, expected, actual)
        seen.add(actual)
    # Referansin gercekten cesitli planlar urettigini dogrula
    assert len(seen) >= 3, seen


def test_pip_counts_match_reference():
    rng = random.Random(7)
    for _ in range(100):
        board = _random_plan_board(rng)
        assert P.pip_counts(board) == _ref_pip_counts(board)


def test_borne_off_match_reference():
    rng = random.Random(11)
    for _ in range(100):
        board = _random_plan_board(rng)
        assert P.player_borne_off(board) == _ref_player_borne_off(board)
        assert P.opponent_borne_off(board) == _ref_opponent_borne_off(board)


def test_is_race_matches_reference():
    rng = random.Random(13)
    for _ in range(200):
        board = _random_plan_board(rng)
        assert P.is_race(board) == _ref_is_race(board)


def test_is_crashed_matches_reference():
    rng = random.Random(17)
    for _ in range(200):
        board = _random_plan_board(rng)
        assert P.is_crashed(board) == _ref_is_crashed(board)


# ----------------------------------------------------------------------
# Donusumler
# ----------------------------------------------------------------------


def test_plan_board_round_trip():
    rng = random.Random(19)
    for _ in range(100):
        board = _random_plan_board(rng)
        for turn in (1, -1):
            plan_board = P.to_plan_board(board, turn)
            assert P.from_plan_board(plan_board, turn) == list(board)


def test_flip_plan_board_is_involution():
    rng = random.Random(23)
    for _ in range(100):
        board = _random_plan_board(rng)
        plan_board = P.to_plan_board(board, 1)
        flipped = P.flip_plan_board(plan_board)
        assert P.flip_plan_board(flipped) == plan_board


def test_flip_plan_board_swaps_players():
    """``flip`` sonrasi oyuncu/rakip planlari **yer degistirmeli**."""
    rng = random.Random(29)
    for _ in range(100):
        board = _random_plan_board(rng)
        plan_board = P.to_plan_board(board, 1)
        flipped = P.flip_plan_board(plan_board)
        player, opponent = P.classify_plan_board(plan_board), P.classify_plan_board(flipped)
        # Cevrilmis tahtada roller takas edilir
        assert P.classify_plan_board(flipped) == opponent
        assert P.classify_plan_board(P.flip_plan_board(flipped)) == player
        assert P.classify_plan_board(plan_board) == _ref_classify(plan_board)


def test_classify_opponent_is_flip_of_classify():
    rng = random.Random(31)
    for _ in range(100):
        board = _random_plan_board(rng)
        for turn in (1, -1):
            assert P.classify_opponent(board, turn) == P.classify(
                P.from_plan_board(P.flip_plan_board(P.to_plan_board(board, turn)), turn),
                turn,
            )


# ----------------------------------------------------------------------
# Cift indeksi
# ----------------------------------------------------------------------


def test_pair_index_bounds():
    rng = random.Random(37)
    for _ in range(200):
        board = _random_plan_board(rng)
        for turn in (1, -1):
            index = P.pair_index(*P.classify_pair(board, turn))
            assert index == P.PURERACE_PAIR or 0 <= index < P.NUM_CONTACT_PAIRS


def test_pair_index_matches_ranks():
    rng = random.Random(41)
    for _ in range(200):
        board = _random_plan_board(rng)
        plan, opponent = P.classify_pair(board, 1)
        index = P.pair_index(plan, opponent)
        if plan == "purerace" or opponent == "purerace":
            assert index == P.PURERACE_PAIR
        else:
            assert index == (P.plan_rank(plan) - 1) * 4 + (P.plan_rank(opponent) - 1)


def test_plan_index_matches_plans_order():
    for i, name in enumerate(P.PLANS):
        assert P.plan_index(name) == i
    with pytest.raises(P.OpeningPlanError):
        P.plan_index("nope")


def test_invalid_turn_rejected():
    with pytest.raises(P.OpeningPlanError):
        P.to_plan_board(refgen.START_BOARD, 0)
    with pytest.raises(P.OpeningPlanError):
        P.classify(refgen.START_BOARD, 2)


def test_invalid_board_length_rejected():
    with pytest.raises(P.OpeningPlanError):
        P.to_plan_board([0] * 25, 1)
