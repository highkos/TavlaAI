"""F8-15 -- yaris korpusu uretimi (race corpus).

100K korpusunda yaris pozisyonu orani %0,8'dir (841/100.030) cunku
korpus ``max_plies = 40`` ile kesiliyor ve rastgele oyun temas
asamasinda blot biraktigi icin temas surekli yeniden kuruluyor. Tam
oyunlar oynatmak da yetmiyor: 200 rastgele oyunun %1,4'u yaristir.

Bu modul yaris pozisyonlarini **dogrudan ornekler**. Tanim
(``gnubg_er.is_contact`` / ``er_harness.classify_phase``): yaris, tum
Beyaz taslarinin tum Siyah taslarindan geride oldugu (Beyaz 1'e dogru
oynadigi icin "ileride" = kucuk nokta) pozisyondur. Yani bir ``k``
bolme noktasi vardir: Beyaz 1..k, Siyah k..24 uzerinde.

Ornekleme kurallari:
* ``k`` 2..24 arasindan secilir; Beyaz ``k..24``, Siyah ``1..k-1``
  bolgesine dagitilir (Beyaz 1'den 24'e, Siyah 24'ten 1'e oynar).
  Bolgeler **ayrik** olmali: ortak nokta birakilirsa taslar birbirini
  goturur ve tas sayisi 30'dan duser.
* Her taraf 15 tasi, en fazla 5'lik yiginlarla, kendi bolgesine dagitilir.
* Bar tasi yok (tanim geregi yarista bar olamaz).
* Toplam pip sayisi ``[MIN_PIPS, MAX_PIPS]`` araliginda tutulur; cok
  uzun (gercekci olmayan) pozisyonlar atilir.
* Ayni tahta iki kez uretilmez (``seen`` kumesi).

**Oyun sonu yarisi (F8-17).** 15 tasla en dusuk pip sayisi 30'dur (5 tas
24'te, 5 tas 23'te, 5 tas 22'de); yani ``MIN_PIPS`` ayarlanabilir bir
esik degil **yapisal** bir alt sinirdir. Pip'i 30'un altina indirmek icin
tas toplamayi modellemek gerekir: :func:`sample_endgame_board` bunu
yapar ve ``endgame_share`` ile uretime karistirilir.

**Tek tarafli oyun sonu (F8-18).** F8-17'nin ``race`` fazli oyun sonu
pozisyonlarinda hamle yapan taraf daima gerideydi (yapisal sinir), bu
yuzden deger hedefleri sistematik olarak negatifti. :func:`sample_bearoff_board`
tam tersini uretir: tas toplamis (evinde olan) taraf **hamle yapan**
taraf yapilir, boylece faz ``bearoff`` olur ve deger hedefi pozitife
kayar. Saf bearoff (iki taraf da evinde) dislanir; o pozisyonlar F7-105
tam cozucusunun alanidir.

Etiketleme ``opening_corpus.ScoreAwareHintReferee`` ile yapilir; yaris
pozisyonlari skordan bagimsizdir (kup ve skor etkisi yaris fazinda
neredeyse yoktur), bu yuzden varsayilan tek baglam **money**'dir.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

import gnubg_er
import phase_split
import tools.reference_gen as refgen

RACE_CORPUS_VERSION = 4

#: Toplam pip sayisi sinirlari (15 tas, ortalama 1..24 arasi).
MIN_PIPS = 30
MAX_PIPS = 150

#: Oyun sonu yarisi pip sinirlari (F8-17). Alt sinir 1: bir tas 24'te ise
#: 1 pip. Ust sinir ``MAX_PIPS``: geri kalan taraf hala yayilmis olabilir.
ENDGAME_MIN_PIPS = 1
ENDGAME_MAX_PIPS = MAX_PIPS

#: Uretimin ne kadari oyun sonu yarisi olsun (0.0 = F8-15 davranisi).
DEFAULT_ENDGAME_SHARE = 0.0

#: Tek tarafli oyun sonu (F8-18) pip farki siniri. Sinirsiz uretimde
#: medyan fark 77 pip cikiyor; o pozisyonlarda oyun karar verilmis olur
#: ve deger hedefi doyuma ulasir (F8-18.2).
BEAROFF_MAX_PIP_GAP = 40

#: Uretimin ne kadari tek tarafli oyun sonu olsun (F8-18).
DEFAULT_BEAROFF_SHARE = 0.0

#: Bir noktada en fazla tas.
MAX_PER_POINT = 5

#: Varsayilan uretim ve etiketleme parametreleri.
DEFAULT_COUNT = 2000
DEFAULT_SEED = 7
#: ``ml/`` dizini; ``DEFAULT_OUT`` betigin nereden cagrildigindan
#: bagimsiz olsun diye buna gore cozulur (``ml/`` icinden calistirilir).
ML_DIR = Path(__file__).resolve().parent
DEFAULT_OUT = ML_DIR / "artifacts" / "race_corpus_v4.json.gz"
DEFAULT_PLIES = 2


class RaceCorpusError(ValueError):
    """Yaris korpusu girdisi gecersiz."""


def read_corpus(path: str | Path) -> dict:
    """Korpusu okur; ``.gz`` uzantisi seffaf sekilde acilir.

    5.000 pozisyonluk korpus ham JSON olarak 44 MB, gzip'li 2,3 MB.
    Depoda gzip'li tutulur, cagiran taraf farki gormez.
    """
    path = Path(path)
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return json.load(handle)
    return json.loads(path.read_text(encoding="utf-8"))


def write_corpus(path: str | Path, corpus: dict) -> None:
    """Korpusu yazar; ``.gz`` uzantisinda gzip'ler."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(corpus, ensure_ascii=False)
    if path.suffix == ".gz":
        with gzip.open(path, "wt", encoding="utf-8", compresslevel=9) as handle:
            handle.write(text)
        return
    path.write_text(text, encoding="utf-8")


def pip_count(board: Sequence[int], side: int) -> int:
    """``side`` (+1 Beyaz, -1 Siyah) icin pip sayisi."""
    total = 0
    for point in range(1, 25):
        value = int(board[point])
        if side > 0 and value > 0:
            total += value * (25 - point)
        elif side < 0 and value < 0:
            total += -value * point
    if side > 0 and board[0] > 0:
        total += int(board[0]) * 25
    if side < 0 and board[25] < 0:
        total += -int(board[25]) * 25
    return total


def is_race_board(board: Sequence[int]) -> bool:
    """Bar yok ve her Beyaz tasi her Siyah tastan en az onunde mi?

    Beyaz 1'den 24'e, Siyah 24'ten 1'e oynar. Yaris, Beyaz'in **en geri**
    tasinin Siyah'in **en ileri** tasindan onunde olmasidir; yani
    ``min(beyaz noktalari) >= max(siyah noktalari)``. Bu,
    ``gnubg_er`` icindeki ``max_j_white <= min_j_white`` kosulunun nokta
    karsiligidir.
    """
    if int(board[0]) != 0 or int(board[25]) != 0:
        return False
    min_white = 25
    for point in range(1, 25):
        if int(board[point]) > 0:
            min_white = point
            break
    if min_white == 25:
        return False
    max_black = 0
    for point in range(24, 0, -1):
        if int(board[point]) < 0:
            max_black = point
            break
    if max_black == 0:
        return False
    return min_white >= max_black


def borne_off(board: Sequence[int], side: int) -> int:
    """``side`` (+1 Beyaz, -1 Siyah) icin toplanmis tas sayisi.

    **Bar dahil**: bardaki tas tahtada sayilir, yoksa barda tas varken
    fonksiyon onu toplanmis sanar (F8-19.2). ``pip_count`` de bari sayar;
    iki fonksiyon ayni tas kumesini kullanmalidir.
    """
    on_board = 0
    for point in range(1, 25):
        value = int(board[point])
        if side > 0 and value > 0:
            on_board += value
        elif side < 0 and value < 0:
            on_board += -value
    if side > 0 and int(board[0]) > 0:
        on_board += int(board[0])
    if side < 0 and int(board[25]) < 0:
        on_board += -int(board[25])
    return 15 - on_board


def _distribute(rng: random.Random, points: Sequence[int], total: int) -> dict[int, int]:
    """``total`` tasi ``points`` uzerine en fazla ``MAX_PER_POINT``'lik yiginlarla dagitir."""
    counts = {point: 0 for point in points}
    remaining = total
    guard = 0
    while remaining > 0 and guard < 10000:
        guard += 1
        point = rng.choice(points)
        if counts[point] >= MAX_PER_POINT:
            continue
        counts[point] += 1
        remaining -= 1
    if remaining:
        raise RaceCorpusError("taslar dagitilamadi")
    return counts


def sample_race_board(rng: random.Random) -> list[int] | None:
    """Tek bir yaris tahtasi ornekler; sinirlari tutmazsa ``None``."""
    split = rng.randint(2, 24)
    white_points = list(range(split, 25))
    black_points = list(range(1, split))
    if len(white_points) * MAX_PER_POINT < 15 or len(black_points) * MAX_PER_POINT < 15:
        return None

    board = [0] * 26
    for point, count in _distribute(rng, white_points, 15).items():
        board[point] += count
    for point, count in _distribute(rng, black_points, 15).items():
        board[point] -= count

    if not is_race_board(board):
        return None
    white_pips = pip_count(board, 1)
    black_pips = pip_count(board, -1)
    if not (MIN_PIPS <= white_pips <= MAX_PIPS):
        return None
    if not (MIN_PIPS <= black_pips <= MAX_PIPS):
        return None
    return board


def mirror_board(board: Sequence[int]) -> list[int]:
    """Tahtayi renk ve yon olarak aynalar (Beyaz <-> Siyah).

    ``new[p] = -board[25 - p]``. Pip sayilari yer degistirir, yani
    ``pip_count(mirror(b), 1) == pip_count(b, -1)``.
    """
    out = [0] * 26
    for point in range(26):
        out[point] = -int(board[25 - point])
    return out


def sample_endgame_board(
    rng: random.Random,
    *,
    min_pips: int = ENDGAME_MIN_PIPS,
    max_pips: int = ENDGAME_MAX_PIPS,
) -> list[int] | None:
    """Oyun sonu yarisi ornekler: en az bir taraf tas toplamis.

    ``sample_race_board`` her tarafta 15 tas tutar; 15 tasla en dusuk pip
    sayisi 30'dur, yani ``MIN_PIPS`` yapisal bir alt sinirdir. Pip'i 30'un
    altina indirmek icin tas toplamayi modellemek gerekir.

    Kurallar:
    * ``white_low`` Beyaz'in en geri noktasi, ``black_high`` Siyah'in en
      ileri noktasi; ``white_low > black_high`` (temas yok).
    * Beyaz yalnizca ``white_low >= 19`` ise tas toplayabilir (tum taslari
      evinde), Siyah yalnizca ``black_high <= 6`` ise.
    * En az bir taraf tas toplamis olmali; aksi halde ``None``.

    Uretim tek yonlu: ``black_high`` her zaman ``white_low``'un altinda
    secildigi icin Beyaz sistematik olarak geride kalir (F8-17.5). Bu,
    deger hedeflerini negatife kaydirir. Bu yuzden tahta %50 olasilikla
    aynalanir; boylece **hangi rengin** onde oldugu dengelenir. Asagidaki
    yapisal sinir yuzunden bu, "hamle yapan onde" oranini artirmaz.

    **Yapisal sinir (F8-17.7).** Tas toplamis bir pozisyonda hamle yapan
    taraf bearoff modunda olamaz: ``is_bear_off_mode`` yalnizca tum taslari
    evinde olan taraf icin dogrudur ve o taraf ``classify_phase`` tarafindan
    ``bearoff`` sayilir. Yani ``race`` fazindaki her oyun sonu pozisyonunda
    **hamle yapan taraf daima geride olandir** (olculen: 1188 ornekte 1163
    geride, 22 onde). Bu, ornekleyicinin degil faz taniminin sonucudur;
    toplama sayilarini dengelemek, pip farkini sinirlamak veya tahtayi
    aynalamak bunu degistirmez. Sonuc: bu korpustaki deger hedefleri
    sistematik olarak negatiftir ve en iyi hamle etiketi zayif sinyal
    tasir (F8-17.6).
    """
    white_low = rng.randint(2, 24)
    black_high = rng.randint(1, white_low - 1)
    white_off = rng.randint(1, 14) if white_low >= 19 else 0
    black_off = rng.randint(1, 14) if black_high <= 6 else 0
    if not white_off and not black_off:
        return None
    white_points = list(range(white_low, 25))
    black_points = list(range(1, black_high + 1))
    white_total = 15 - white_off
    black_total = 15 - black_off
    if len(white_points) * MAX_PER_POINT < white_total:
        return None
    if len(black_points) * MAX_PER_POINT < black_total:
        return None

    board = [0] * 26
    for point, count in _distribute(rng, white_points, white_total).items():
        board[point] += count
    for point, count in _distribute(rng, black_points, black_total).items():
        board[point] -= count

    if rng.random() < 0.5:
        board = mirror_board(board)

    if not is_race_board(board):
        return None
    white_pips = pip_count(board, 1)
    black_pips = pip_count(board, -1)
    if not (min_pips <= white_pips <= max_pips):
        return None
    if not (min_pips <= black_pips <= max_pips):
        return None
    return board


def bearoff_turn(board: Sequence[int]) -> int:
    """Tas toplama (bear-off) modundaki taraf; yoksa hata.

    ``refgen.is_bear_off_mode`` yalnizca **tum** taslari evinde olan taraf
    icin dogrudur ve ``classify_phase`` o tarafi ``bearoff`` fazina atar.
    """
    if refgen.is_bear_off_mode(board, 1):
        return 1
    if refgen.is_bear_off_mode(board, -1):
        return -1
    raise RaceCorpusError("bearoff modunda taraf yok")


def sample_bearoff_board(
    rng: random.Random,
    *,
    max_pip_gap: int = BEAROFF_MAX_PIP_GAP,
) -> list[int] | None:
    """Tek tarafli oyun sonu ornekler: **hamle yapan taraf evinde**.

    F8-17'nin yapisal sinirini asan uretim. Orada ``race`` fazindaki her
    oyun sonu pozisyonunda hamle yapan taraf daima geride olandi, cunku
    tas toplamis taraf ``bearoff`` fazina atanir. Burada tam tersi
    yapilir: tahta, **evinde olan** taraf (Beyaz 19..24, Siyah 1..6) tas
    toplamis olacak sekilde uretilir ve ``turn`` o tarafa sabitlenir;
    boylece faz ``bearoff`` olur ve deger hedefi pozitife kayar.

    Kurallar:
    * Beyaz 19..24'te ve en az 1 tas toplamis; Siyah 1..``black_high``'te
      ve ``black_high >= 7``, yani Siyah'in en az bir tasi evinin
      disinda. Boylece Siyah bear-off modunda **degil**: saf bearoff
      (iki taraf da evinde) dislanir, o pozisyonlar F7-105 tam
      cozucusunun alanidir.
    * Temas yok: ``white_low >= black_high`` (``is_race_board``).
    * Pip farki ``max_pip_gap`` ile sinirlanir. Sinirsiz uretimde medyan
      fark 77 pip cikiyor; o pozisyonlarda oyun karar verilmis olur ve
      deger hedefi doyuma ulasir (F8-18.2).
    * Tahta %50 olasilikla aynalanir; evinde olan taraf esit siklikta
      Beyaz ve Siyah olur.
    """
    white_off = rng.randint(1, 13)
    white_low = rng.randint(19, 24)
    white_points = list(range(white_low, 25))
    white_total = 15 - white_off
    if len(white_points) * MAX_PER_POINT < white_total:
        return None
    black_high = rng.randint(7, 18)
    black_off = rng.randint(0, 13)
    black_total = 15 - black_off
    black_points = list(range(1, black_high + 1))
    if len(black_points) * MAX_PER_POINT < black_total:
        return None
    # Siyah'in en az bir tasi evinin disinda olmali. Yalnizca ``black_high``
    # secmek yetmez: ``_distribute`` tum taslari 1..6'ya koyabilir ve o
    # zaman iki taraf da bear-off modunda olur (saf bearoff, F7-105 alani).
    black_out = rng.randint(7, black_high)
    rest_points = [point for point in black_points if point != black_out]
    if len(rest_points) * MAX_PER_POINT < black_total - 1:
        return None

    board = [0] * 26
    for point, count in _distribute(rng, white_points, white_total).items():
        board[point] += count
    board[black_out] -= 1
    for point, count in _distribute(rng, rest_points, black_total - 1).items():
        board[point] -= count

    if not is_race_board(board):
        return None
    if abs(pip_count(board, 1) - pip_count(board, -1)) > max_pip_gap:
        return None
    if rng.random() < 0.5:
        board = mirror_board(board)
    return board


def generate_race_positions(
    count: int,
    *,
    seed: int = DEFAULT_SEED,
    max_attempts: int | None = None,
    phases: Sequence[str] = ("race",),
    endgame_share: float = DEFAULT_ENDGAME_SHARE,
    bearoff_share: float = DEFAULT_BEAROFF_SHARE,
) -> list[dict]:
    """``count`` adet benzersiz yaris pozisyonu uretir.

    Her pozisyon ``{"board", "turn", "whiteOff", "blackOff", "whitePips",
    "blackPips", "phase"}`` sozlugudur. ``turn`` rastgele ±1'dir.

    ``phases`` ile hangi fazlarin kabul edilecegi secilir. Varsayilan
    yalnizca ``race``: ``bearoff`` pozisyonlari ayri bir tam cozum
    moduluyle karsilaniyor (F7-105), ``closed`` ise yarista olusamaz.

    ``endgame_share`` uretimin ne kadarini :func:`sample_endgame_board`'a
    ayirir (0.0 = yalnizca yayilmis yaris, F8-15 davranisi).
    ``bearoff_share`` ise :func:`sample_bearoff_board`'a ayirir (F8-18);
    ikisinin toplami 1'i asamaz. Tek tarafli oyun sonunda ``turn`` evinde
    olan tarafa sabitlenir, yani faz daima ``bearoff`` olur.
    """
    if count <= 0:
        raise RaceCorpusError("count pozitif olmali: %r" % (count,))
    allowed = tuple(phases)
    if not allowed:
        raise RaceCorpusError("phases bos olamaz")
    if not 0.0 <= endgame_share <= 1.0:
        raise RaceCorpusError("endgame_share 0..1 olmali: %r" % (endgame_share,))
    if not 0.0 <= bearoff_share <= 1.0:
        raise RaceCorpusError("bearoff_share 0..1 olmali: %r" % (bearoff_share,))
    if endgame_share + bearoff_share > 1.0:
        raise RaceCorpusError(
            "endgame_share + bearoff_share <= 1 olmali: %r"
            % (endgame_share + bearoff_share,)
        )
    from er_harness import classify_phase  # noqa: PLC0415

    rng = random.Random(seed)
    limit = max_attempts if max_attempts is not None else count * 200
    seen: set[tuple] = set()
    out: list[dict] = []
    attempts = 0
    while len(out) < count and attempts < limit:
        attempts += 1
        draw = rng.random()
        turn: int | None = None
        if draw < bearoff_share:
            board = sample_bearoff_board(rng)
            if board is not None:
                turn = bearoff_turn(board)
        elif draw < bearoff_share + endgame_share:
            board = sample_endgame_board(rng)
        else:
            board = sample_race_board(rng)
        if board is None:
            continue
        key = tuple(board)
        if key in seen:
            continue
        if turn is None:
            turn = 1 if rng.random() < 0.5 else -1
        phase = classify_phase(board, turn)
        if phase not in allowed:
            continue
        seen.add(key)
        out.append(
            {
                "board": board,
                "turn": turn,
                "whiteOff": borne_off(board, 1),
                "blackOff": borne_off(board, -1),
                "whitePips": pip_count(board, 1),
                "blackPips": pip_count(board, -1),
                "phase": phase,
            }
        )
    if len(out) < count:
        raise RaceCorpusError(
            "yeterli benzersiz yaris pozisyonu uretilemedi: %d/%d (%d deneme)"
            % (len(out), count, attempts)
        )
    return out


def check_corpus(corpus: dict, *, min_count: int = 1) -> list[str]:
    """Korpus tutarlilik denetimi; ihlalleri metin olarak dondurur."""
    violations: list[str] = []
    positions = corpus.get("positions", [])
    if len(positions) < min_count:
        violations.append("pozisyon: %d < %d" % (len(positions), min_count))
    allowed_phases = tuple(corpus.get("phases") or ("race",))
    seen: set[tuple] = set()
    for index, position in enumerate(positions):
        board = position["board"]
        if len(board) != 26:
            violations.append("%d: tahta uzunlugu %d" % (index, len(board)))
            continue
        if not is_race_board(board):
            violations.append("%d: yaris degil" % index)
        total = sum(abs(int(c)) for c in board)
        white_off = int(position.get("whiteOff") or 0)
        black_off = int(position.get("blackOff") or 0)
        if total + white_off + black_off != 30:
            violations.append(
                "%d: tas sayisi %d (toplanmis %d+%d)"
                % (index, total, white_off, black_off)
            )
        if borne_off(board, 1) != white_off:
            violations.append("%d: whiteOff uyusmuyor" % index)
        if borne_off(board, -1) != black_off:
            violations.append("%d: blackOff uyusmuyor" % index)
        key = tuple(board)
        if key in seen:
            violations.append("%d: yinelenen tahta" % index)
        seen.add(key)
        if position.get("whitePips") != pip_count(board, 1):
            violations.append("%d: whitePips uyusmuyor" % index)
        if position.get("blackPips") != pip_count(board, -1):
            violations.append("%d: blackPips uyusmuyor" % index)
        if position.get("phase") not in allowed_phases:
            violations.append("%d: faz %r" % (index, position.get("phase")))
    return violations


def _label_chunk(payload: tuple) -> list[tuple[int, list[dict] | None, dict | None]]:
    """Paralel isci: bir pozisyon dilimini etiketler.

    Her isci kendi ``ScoreAwareHintReferee``'sini (dolayisiyla kendi
    ``gnubg-cli`` surecini) kurar; gnubg tek surecte seri calistigi icin
    hizlanma yalnizca surec paralelligiyle elde edilir.

    Tek bir pozisyonun gnubg hatasi (ornegin zaman asimi) tum kosuyu
    dusurmez: o pozisyon ``(index, None, None)`` olarak dondurulur ve
    ``build_corpus`` tarafindan atlanir (``labelFailures``).
    """
    exe, context_index, plies, timeout, items = payload
    import opening_corpus as OC  # noqa: PLC0415

    context = OC.SCORE_CONTEXTS[context_index]
    referee = OC.ScoreAwareHintReferee(exe, context, plies=plies, timeout=timeout)
    out: list[tuple[int, list[dict] | None, dict | None]] = []
    for index, position, dice in items:
        opening_position = OC.OpeningPosition(
            name="race-%05d" % index,
            game_id=index,
            ply=0,
            board=list(position["board"]),
            turn=int(position["turn"]),
            dice=list(dice),
            white_off=int(position["whiteOff"]),
            black_off=int(position["blackOff"]),
            plan="purerace",
            opponent_plan="purerace",
            pair_index=-1,
            opening=False,
        )
        try:
            label_dict = OC.label_position(referee, opening_position)
        except Exception:  # noqa: BLE001 - gnubg hatasi kosuyu dusurmemeli
            out.append((index, None, None))
            continue
        out.append((index, opening_position.candidates, label_dict))
    return out


def _chunks(items: Sequence[Any], workers: int) -> list[list[Any]]:
    """``items``'i kabaca esit ``workers`` dilime boler."""
    size = max(1, (len(items) + workers - 1) // workers)
    return [list(items[i : i + size]) for i in range(0, len(items), size)]


def build_corpus(
    count: int = DEFAULT_COUNT,
    *,
    seed: int = DEFAULT_SEED,
    label: bool = True,
    plies: int = DEFAULT_PLIES,
    gnubg: Path | None = None,
    timeout: int = 60,
    progress: bool = True,
    endgame_share: float = DEFAULT_ENDGAME_SHARE,
    bearoff_share: float = DEFAULT_BEAROFF_SHARE,
    phases: Sequence[str] = ("race",),
    workers: int = 1,
) -> dict:
    """Yaris korpusunu uretir ve (istege bagli) gnubg ile etiketler.

    ``workers > 1`` etiketlemeyi surec havuzuna dagitir; sonuc ``workers``
    degerinden **bagimsizdir** (dice dizisi ve pozisyon sirasi onceden
    sabitlenir).
    """
    positions = generate_race_positions(
        count,
        seed=seed,
        endgame_share=endgame_share,
        bearoff_share=bearoff_share,
        phases=phases,
    )
    corpus = {
        "version": RACE_CORPUS_VERSION,
        "kind": "race",
        "seed": seed,
        "plies": plies if label else 0,
        "pipRange": [MIN_PIPS, MAX_PIPS],
        "phases": list(phases),
        "endgameShare": float(endgame_share),
        "endgamePipRange": [ENDGAME_MIN_PIPS, ENDGAME_MAX_PIPS],
        "endgameMirrored": True,
        "bearoffShare": float(bearoff_share),
        "bearoffMaxPipGap": int(BEAROFF_MAX_PIP_GAP),
        "positions": positions,
    }
    if not label:
        return corpus

    import opening_corpus as OC  # noqa: PLC0415

    exe = gnubg_er.find_gnubg(gnubg)
    if exe is None:
        raise RaceCorpusError("gnubg-cli bulunamadi")
    context = OC.SCORE_CONTEXTS[0]
    if context.name != "money":
        raise RaceCorpusError("ilk skor baglami money olmali: %r" % (context.name,))

    rng = random.Random(seed ^ 0x5ACE)
    dice_list: list[list[int]] = []
    for _ in positions:
        d1 = rng.randint(1, 6)
        d2 = rng.randint(1, 6)
        dice_list.append([d1, d1, d1, d1] if d1 == d2 else [d1, d2])
    for position, dice in zip(positions, dice_list):
        position["dice"] = dice

    context_index = OC.SCORE_CONTEXTS.index(context)
    done = 0
    failed = 0
    if workers <= 1:
        referee = OC.ScoreAwareHintReferee(exe, context, plies=plies, timeout=timeout)
        for index, position in enumerate(positions):
            if progress and index and index % 50 == 0:
                print("  etiketlendi %d/%d" % (index, len(positions)), flush=True)
            opening_position = OC.OpeningPosition(
                name="race-%05d" % index,
                game_id=index,
                ply=0,
                board=list(position["board"]),
                turn=int(position["turn"]),
                dice=list(dice_list[index]),
                white_off=int(position["whiteOff"]),
                black_off=int(position["blackOff"]),
                plan="purerace",
                opponent_plan="purerace",
                pair_index=-1,
                opening=False,
            )
            try:
                label_dict = OC.label_position(referee, opening_position)
            except Exception:  # noqa: BLE001 - gnubg hatasi kosuyu dusurmemeli
                failed += 1
                continue
            position["candidates"] = opening_position.candidates
            position["labels"] = {context.name: label_dict}
        if failed:
            corpus["labelFailures"] = failed
            if progress:
                print("  uyari: %d pozisyon etiketlenemedi (atlandi)" % failed, flush=True)
        return corpus

    items = [(i, p, dice_list[i]) for i, p in enumerate(positions)]
    payloads = [
        (exe, context_index, plies, timeout, chunk)
        for chunk in _chunks(items, workers)
    ]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for result in pool.map(_label_chunk, payloads):
            for index, candidates, label_dict in result:
                if candidates is None or label_dict is None:
                    failed += 1
                    continue
                positions[index]["candidates"] = candidates
                positions[index]["labels"] = {context.name: label_dict}
            done += len(result)
            if progress:
                print("  etiketlendi %d/%d" % (done, len(positions)), flush=True)
    if failed:
        corpus["labelFailures"] = failed
        if progress:
            print("  uyari: %d pozisyon etiketlenemedi (atlandi)" % failed, flush=True)
    return corpus


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Yaris korpusu uret (F8-15)")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--plies", type=int, default=DEFAULT_PLIES)
    parser.add_argument("--gnubg", type=Path, default=None)
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="tek gnubg cagrisi icin saniye (paralel kosuda 120 onerilir)",
    )
    parser.add_argument("--no-label", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument(
        "--endgame-share",
        type=float,
        default=DEFAULT_ENDGAME_SHARE,
        help="uretimin ne kadari oyun sonu yarisi olsun (0..1)",
    )
    parser.add_argument(
        "--bearoff-share",
        type=float,
        default=DEFAULT_BEAROFF_SHARE,
        help="uretimin ne kadari tek tarafli oyun sonu olsun (0..1, F8-18)",
    )
    parser.add_argument(
        "--phases",
        default="race",
        help="kabul edilen fazlar, virgulle ayrilmis (orn. 'race,bearoff')",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=min(8, os.cpu_count() or 1),
        help="paralel etiketleme sureci sayisi (1 = seri)",
    )
    args = parser.parse_args(argv)

    corpus = build_corpus(
        args.count,
        seed=args.seed,
        label=not args.no_label,
        plies=args.plies,
        gnubg=args.gnubg,
        timeout=args.timeout,
        progress=not args.quiet,
        endgame_share=args.endgame_share,
        bearoff_share=args.bearoff_share,
        phases=tuple(p.strip() for p in args.phases.split(",") if p.strip()),
        workers=args.workers,
    )
    violations = check_corpus(corpus, min_count=args.count)
    if violations:
        for violation in violations[:20]:
            print("IHLAL:", violation, file=sys.stderr)
        return 1
    write_corpus(args.out, corpus)
    print("yazildi %s (%d pozisyon)" % (args.out, len(corpus["positions"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
