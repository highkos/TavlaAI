"""F8-14 -- oyun plani siniflandiricisi (bgsage ``classify_game_plan`` portu).

Neden bu modul var: F8-14 acilis agi, pozisyonu **plan** bazinda uzmanlastirmak
istiyor. Mevcut ``er_harness.classify_phase`` yalnizca ``bar/bearoff/closed/race/
contact`` ayrimini yapar; bu, acilista hangi stratejinin oynandigini soylemez.
bgsage (Mark Higgins, MPL-2.0) tam olarak ihtiyac duydugumuz 5'li taksonomiyi
kullaniyor::

    purerace | racing | attacking | priming | anchoring

Bu modul o siniflandiricinin **birebir portudur** (``cpp/src/encoding.cpp``
``classify_game_plan`` / ``classify_contact_game_plan`` ve ``cpp/src/board.cpp``
``is_race`` / ``pip_counts`` / ``player_borne_off`` / ``opponent_borne_off``).

Tahta duzeni
------------
Proje tahtasi **mutlak** (Beyaz perspektifi): ``board[0]`` = Beyaz bar,
``board[1..24]`` = haneler, ``board[25]`` = Siyah bar; pozitif = Beyaz.
Beyaz 1->24 oynar, evi 19-24; Siyah 24->1 oynar, evi 1-6.

bgsage tahtasi **sira kimdeyse onun** perspektifindedir: ``b[0]`` = oyuncunun
bari, ``b[1..24]`` = oyuncunun **kendi** evinden numaralanmis haneler,
``b[25]`` = rakibin bari; pozitif = oyuncu. Donusum :func:`to_plan_board` ile
yapilir ve :func:`from_plan_board` ile geri alinir (round-trip test edilir).
"""

from __future__ import annotations

from typing import Sequence

#: bgsage ``GamePlan`` sirasi. Dizin = ``pair_index`` icindeki rank - 1.
PLANS: tuple[str, ...] = ("purerace", "racing", "attacking", "priming", "anchoring")

#: Temas planlari (``purerace`` disinda kalanlar), bgsage rank sirasiyla.
CONTACT_PLANS: tuple[str, ...] = ("racing", "attacking", "priming", "anchoring")

#: ``pair_index`` icin temas plani sayisi (bgsage ``NUM_CONTACT_PAIRS`` = 16).
NUM_CONTACT_PAIRS = 16

#: ``purerace`` cifti icin ozel indeks (bgsage ``-1``).
PURERACE_PAIR = -1


class OpeningPlanError(ValueError):
    """Gecersiz tahta veya plan adi."""


# ----------------------------------------------------------------------
# Tahta donusumu
# ----------------------------------------------------------------------


def _check_board(board: Sequence[int]) -> None:
    if len(board) < 26:
        raise OpeningPlanError("board en az 26 eleman olmali: %d" % len(board))


def to_plan_board(board: Sequence[int], turn: int) -> list[int]:
    """Proje tahtasini **sira kimdeyse onun** perspektifine cevirir.

    ``turn = +1`` (Beyaz sirada): Beyaz oyuncudur, kendi 1-hanesi proje 24-hanesidir,
    bu yuzden haneler aynalanir. ``turn = -1`` (Siyah sirada): Siyah oyuncudur,
    kendi 1-hanesi proje 1-hanesidir, bu yuzden yalnizca isaretler ters cevrilir.
    """
    _check_board(board)
    if turn not in (1, -1):
        raise OpeningPlanError("turn +1 veya -1 olmali: %r" % (turn,))

    out = [0] * 26
    if turn > 0:
        # Beyaz oyuncu: kendi bari proje ``board[0]`` (isaretli, pozitif),
        # rakibin bari proje ``board[25]`` (isaretli, negatif) -> sayima cevrilir.
        out[0] = -int(board[25])
        for i in range(1, 25):
            out[i] = int(board[25 - i])
        out[25] = int(board[0])
    else:
        # Siyah oyuncu: kendi bari proje ``board[25]`` (negatif) -> sayima cevrilir,
        # rakibin bari proje ``board[0]`` (pozitif).
        out[0] = int(board[0])
        for i in range(1, 25):
            out[i] = -int(board[i])
        out[25] = -int(board[25])
    return out


def from_plan_board(plan_board: Sequence[int], turn: int) -> list[int]:
    """:func:`to_plan_board` islemini geri alir (round-trip garantisi)."""
    _check_board(plan_board)
    if turn not in (1, -1):
        raise OpeningPlanError("turn +1 veya -1 olmali: %r" % (turn,))

    out = [0] * 26
    if turn > 0:
        out[0] = int(plan_board[25])
        for i in range(1, 25):
            out[i] = int(plan_board[25 - i])
        out[25] = -int(plan_board[0])
    else:
        out[0] = int(plan_board[0])
        for i in range(1, 25):
            out[i] = -int(plan_board[i])
        out[25] = -int(plan_board[25])
    return out


def flip_plan_board(plan_board: Sequence[int]) -> list[int]:
    """Oyuncu perspektifindeki tahtayi rakibin perspektifine cevirir."""
    _check_board(plan_board)
    out = [0] * 26
    out[0] = int(plan_board[25])
    for i in range(1, 25):
        out[i] = -int(plan_board[25 - i])
    out[25] = int(plan_board[0])
    return out


# ----------------------------------------------------------------------
# Yardimcilar (bgsage board.cpp birebir)
# ----------------------------------------------------------------------


def player_checkers_on_board(board: Sequence[int]) -> int:
    """Oyuncunun tahtadaki taslari (bar dahil)."""
    n = int(board[25])
    for i in range(1, 25):
        if board[i] > 0:
            n += int(board[i])
    return n


def player_borne_off(board: Sequence[int]) -> int:
    """Oyuncunun topladigi tas sayisi."""
    return 15 - player_checkers_on_board(board)


def opponent_borne_off(board: Sequence[int]) -> int:
    """Rakibin topladigi tas sayisi."""
    n = int(board[0])
    for i in range(1, 25):
        if board[i] < 0:
            n -= int(board[i])
    return 15 - n


def pip_counts(board: Sequence[int]) -> tuple[int, int]:
    """``(oyuncu pip, rakip pip)`` -- bar 25 pip sayilir."""
    pip1 = 0
    pip2 = 0
    for i in range(1, 25):
        if board[i] > 0:
            pip1 += i * int(board[i])
        if board[i] < 0:
            pip2 -= (25 - i) * int(board[i])
    pip1 += 25 * int(board[25])
    pip2 += 25 * int(board[0])
    return pip1, pip2


def is_race(board: Sequence[int]) -> bool:
    """Temas kirilmis mi (saf yaris).

    Bar'da tas varsa yaris degildir. Oyuncunun en ileri tasi rakibin en geri
    tasini gecmediyse (``max1 <= min2``) temas hala vardir.
    """
    # bgsage'de **iki bar da isaretsiz sayimdir** (``b[0]`` = rakip barindaki tas
    # sayisi, ``b[25]`` = oyuncunun barindaki tas sayisi), bu yuzden ``> 0``
    # kontrolu "iki taraftan birinin barinda tas var" demektir.
    if int(board[0]) > 0 or int(board[25]) > 0:
        return False

    max1 = 0
    for i in range(24, 0, -1):
        if board[i] > 0:
            max1 = i
            break
    min2 = 25
    for i in range(1, 25):
        if board[i] < 0:
            min2 = i
            break
    return max1 <= min2


def is_crashed(board: Sequence[int]) -> bool:
    """Iki taraftan birinin ev duvari cokuyor mu (bgsage ``is_crashed``)."""
    outfield_p1 = 0
    for i in range(7, 19):
        if board[i] > 0:
            outfield_p1 += int(board[i])
    opp_side_p1 = int(board[25])
    for i in range(19, 25):
        if board[i] > 0:
            opp_side_p1 += int(board[i])
    p1_crashed = outfield_p1 == 0 and opp_side_p1 > 0 and board[6] <= 0

    outfield_p2 = 0
    for i in range(7, 19):
        if board[i] < 0:
            outfield_p2 -= int(board[i])
    opp_side_p2 = int(board[0])
    for i in range(1, 7):
        if board[i] < 0:
            opp_side_p2 -= int(board[i])
    p2_crashed = outfield_p2 == 0 and opp_side_p2 > 0 and board[19] >= 0

    return p1_crashed or p2_crashed


# ----------------------------------------------------------------------
# Siniflandirici (bgsage encoding.cpp birebir)
# ----------------------------------------------------------------------


def classify_contact_game_plan(
    board: Sequence[int], player_pips: int, opponent_pips: int
) -> str:
    """Temas pozisyonunun planini dondurur (``purerace`` asla donmez)."""
    # Rakibin geri taslari: oyuncunun evinde (1-6) + bar
    n_opp_back = int(board[0])
    for i in range(1, 7):
        if board[i] < 0:
            n_opp_back -= int(board[i])

    if n_opp_back == 0:
        # Prime/blitz edilecek rakip geri tasi yok
        if player_pips < opponent_pips:
            return "racing"

        n_player_back = 0
        for i in range(19, 25):
            if board[i] > 0:
                n_player_back += int(board[i])
        n_player_back += int(board[25])

        if n_player_back > 1:
            return "anchoring"

        n_player_borne = player_borne_off(board)
        n_opp_borne = opponent_borne_off(board)
        n_opp_offside = int(board[0])
        for i in range(1, 14):
            if board[i] < 0:
                n_opp_offside -= int(board[i])

        if n_opp_borne > n_player_borne and n_opp_offside == 0:
            return "attacking"
        return "racing"

    # Rakibin geri taslari var
    if player_pips < opponent_pips:
        # Oyuncu yarista onde
        n_out = 0
        for i in range(7, 13):
            if board[i] > 0:
                n_out += int(board[i])
        n_rest = 0
        for i in range(13, 25):
            if board[i] > 0:
                n_rest += int(board[i])
        n_rest += int(board[25])

        if n_rest == 0 and n_out < 4:
            return "racing"

        n_zone = 0
        for i in range(1, 13):
            if board[i] > 0:
                n_zone += int(board[i])

        if n_zone >= 8:
            # Cephane var: saldir, yaris, prime veya anchor?
            n_opp_anchors = 0
            for i in range(1, 7):
                if board[i] < -1:
                    n_opp_anchors += 1
            if n_opp_anchors >= 2:
                return "racing"

            if int(board[0]) > 0:
                return "attacking"

            opp_blot_pnt = -1
            for i in range(1, 7):
                if board[i] == -1:
                    opp_blot_pnt = i
                    break

            if opp_blot_pnt >= 0:
                player_checker_above = False
                for i in range(opp_blot_pnt + 1, 7):
                    if board[i] > 0:
                        player_checker_above = True
                        break
                return "attacking" if player_checker_above else "racing"

            n_player_back = 0
            for i in range(19, 25):
                if board[i] > 0:
                    n_player_back += int(board[i])
            n_player_back += int(board[25])

            if n_player_back < 2:
                opp_max = 0 if int(board[0]) > 0 else -1
                for i in range(1, 6):
                    if board[i] < 0:
                        opp_max = i

                if opp_max != -1:
                    max_prime = 0
                    n_prime = 0
                    for i in range(opp_max + 1, 12):
                        if board[i] > 1:
                            n_prime += 1
                            if n_prime > max_prime:
                                max_prime = n_prime
                        else:
                            n_prime = 0
                    if max_prime >= 3:
                        return "priming"
                return "racing"

            return "attacking"

        # Yeterli cephane yok
        return "racing"

    # Oyuncu yarista geride (player_pips >= opponent_pips)
    n_player_borne = player_borne_off(board)
    n_opp_borne = opponent_borne_off(board)
    n_player_offside = int(board[25])
    for i in range(13, 25):
        if board[i] > 0:
            n_player_offside += int(board[i])
    n_opp_offside = int(board[0])
    for i in range(1, 14):
        if board[i] < 0:
            n_opp_offside -= int(board[i])

    if n_player_borne > n_opp_borne and n_player_offside == 0:
        return "racing"

    n_home_anchors = 0
    for i in range(1, 7):
        if board[i] > 1:
            n_home_anchors += 1

    has_deep_point = False
    for i in range(1, 4):
        if board[i] >= 2:
            has_deep_point = True
            break

    has_gap = False
    for i in range(4, 7):
        if board[i] <= 0:
            has_gap = True
            break

    total = player_pips + opponent_pips
    pip_diff_ratio = (
        2.0 * (player_pips - opponent_pips) / total if total > 0 else 0.0
    )

    if n_home_anchors < 4 and has_deep_point and has_gap:
        if pip_diff_ratio <= 0.1:
            return "attacking"

        n_player_back = 0
        for i in range(19, 25):
            if board[i] > 0:
                n_player_back += int(board[i])
        n_player_back += int(board[25])

        return "racing" if n_player_back < 2 else "anchoring"

    opp_has_high_anchor = False
    for i in range(4, 7):
        if board[i] <= -2:
            opp_has_high_anchor = True
            break

    if opp_has_high_anchor:
        n_player_back = 0
        for i in range(19, 25):
            if board[i] > 0:
                n_player_back += int(board[i])
        n_player_back += int(board[25])

        if n_player_back >= 2:
            return "anchoring"

        n_opp_blots = 1 if int(board[0]) > 0 else 0
        for i in range(1, 13):
            if board[i] == -1:
                n_opp_blots += 1

        if n_opp_blots > 0 and pip_diff_ratio <= 0.1:
            return "attacking"
        return "racing"

    n_primers = 0
    for i in range(4, 13):
        if board[i] >= 1:
            n_primers += 1
    n_primers_bar = 0
    for i in range(5, 9):
        if board[i] >= 1:
            n_primers_bar += 1

    if n_primers >= 4 or n_primers_bar >= 3:
        return "priming"

    n_opp_blots = 1 if int(board[0]) > 0 else 0
    for i in range(1, 13):
        if board[i] == -1:
            n_opp_blots += 1

    if n_opp_blots > 0 and pip_diff_ratio <= 0.1:
        return "attacking"

    n_player_back = 0
    for i in range(19, 25):
        if board[i] > 0:
            n_player_back += int(board[i])
    n_player_back += int(board[25])

    # bgsage: ``return (n_player_back >= 2) ? ANCHORING : PRIMING;``
    return "anchoring" if n_player_back >= 2 else "priming"


def classify_plan_board(board: Sequence[int]) -> str:
    """**Oyuncu perspektifindeki** tahtanin planini dondurur."""
    _check_board(board)
    if is_race(board):
        return "purerace"
    player_pips, opponent_pips = pip_counts(board)
    return classify_contact_game_plan(board, player_pips, opponent_pips)


def classify(board: Sequence[int], turn: int) -> str:
    """Proje tahtasi + sira icin **sirada olan oyuncunun** planini dondurur."""
    return classify_plan_board(to_plan_board(board, turn))


def classify_opponent(board: Sequence[int], turn: int) -> str:
    """Rakibin plani: tahta cevrilip yeniden siniflandirilir (F8-14 adim 4)."""
    return classify_plan_board(flip_plan_board(to_plan_board(board, turn)))


def classify_pair(board: Sequence[int], turn: int) -> tuple[str, str]:
    """``(oyuncu plani, rakip plani)`` -- bgsage ``classify_game_plans``."""
    plan_board = to_plan_board(board, turn)
    return classify_plan_board(plan_board), classify_plan_board(
        flip_plan_board(plan_board)
    )


def plan_rank(plan: str) -> int:
    """Temas planinin bgsage rank'i (``racing``=1 .. ``anchoring``=4)."""
    try:
        return CONTACT_PLANS.index(plan) + 1
    except ValueError:
        raise OpeningPlanError("temas plani degil: %r" % (plan,)) from None


def pair_index(player_plan: str, opponent_plan: str) -> int:
    """``(oyuncu, rakip)`` plan ciftini 0-15 indeksine (veya -1) esler.

    bgsage ``NUM_PAIR_NNS = 17``: 1 ``purerace`` + 16 temas cifti. Iki taraftan
    biri ``purerace`` ise cift temas cifti degildir ve ``-1`` doner.
    """
    if player_plan == "purerace" or opponent_plan == "purerace":
        return PURERACE_PAIR
    return (plan_rank(player_plan) - 1) * 4 + (plan_rank(opponent_plan) - 1)


def plan_index(plan: str) -> int:
    """Plan adini :data:`PLANS` icindeki dizinine cevirir."""
    try:
        return PLANS.index(plan)
    except ValueError:
        raise OpeningPlanError("bilinmeyen plan: %r" % (plan,)) from None
