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
  kisa (neredeyse bitmis) ve cok uzun (gercekci olmayan) pozisyonlar
  atilir.
* Ayni tahta iki kez uretilmez (``seen`` kumesi).

Etiketleme ``opening_corpus.ScoreAwareHintReferee`` ile yapilir; yaris
pozisyonlari skordan bagimsizdir (kup ve skor etkisi yaris fazinda
neredeyse yoktur), bu yuzden varsayilan tek baglam **money**'dir.
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

import gnubg_er
import phase_split
import tools.reference_gen as refgen

RACE_CORPUS_VERSION = 1

#: Toplam pip sayisi sinirlari (15 tas, ortalama 1..24 arasi).
MIN_PIPS = 30
MAX_PIPS = 150

#: Bir noktada en fazla tas.
MAX_PER_POINT = 5

#: Varsayilan uretim ve etiketleme parametreleri.
DEFAULT_COUNT = 2000
DEFAULT_SEED = 7
DEFAULT_OUT = "ml/artifacts/race_corpus_v1.json.gz"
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


def generate_race_positions(
    count: int,
    *,
    seed: int = DEFAULT_SEED,
    max_attempts: int | None = None,
    phases: Sequence[str] = ("race",),
) -> list[dict]:
    """``count`` adet benzersiz yaris pozisyonu uretir.

    Her pozisyon ``{"board", "turn", "whiteOff", "blackOff", "whitePips",
    "blackPips", "phase"}`` sozlugudur. ``turn`` rastgele ±1'dir.

    ``phases`` ile hangi fazlarin kabul edilecegi secilir. Varsayilan
    yalnizca ``race``: ``bearoff`` pozisyonlari ayri bir tam cozum
    moduluyle karsilaniyor (F7-105), ``closed`` ise yarista olusamaz.
    """
    if count <= 0:
        raise RaceCorpusError("count pozitif olmali: %r" % (count,))
    allowed = tuple(phases)
    if not allowed:
        raise RaceCorpusError("phases bos olamaz")
    from er_harness import classify_phase  # noqa: PLC0415

    rng = random.Random(seed)
    limit = max_attempts if max_attempts is not None else count * 200
    seen: set[tuple] = set()
    out: list[dict] = []
    attempts = 0
    while len(out) < count and attempts < limit:
        attempts += 1
        board = sample_race_board(rng)
        if board is None:
            continue
        key = tuple(board)
        if key in seen:
            continue
        turn = 1 if rng.random() < 0.5 else -1
        phase = classify_phase(board, turn)
        if phase not in allowed:
            continue
        seen.add(key)
        out.append(
            {
                "board": board,
                "turn": turn,
                "whiteOff": 0,
                "blackOff": 0,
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
    seen: set[tuple] = set()
    for index, position in enumerate(positions):
        board = position["board"]
        if len(board) != 26:
            violations.append("%d: tahta uzunlugu %d" % (index, len(board)))
            continue
        if not is_race_board(board):
            violations.append("%d: yaris degil" % index)
        total = sum(abs(int(c)) for c in board)
        if total != 30:
            violations.append("%d: tas sayisi %d" % (index, total))
        key = tuple(board)
        if key in seen:
            violations.append("%d: yinelenen tahta" % index)
        seen.add(key)
        if position.get("whitePips") != pip_count(board, 1):
            violations.append("%d: whitePips uyusmuyor" % index)
        if position.get("blackPips") != pip_count(board, -1):
            violations.append("%d: blackPips uyusmuyor" % index)
        if position.get("phase") != "race":
            violations.append("%d: faz %r" % (index, position.get("phase")))
    return violations


def build_corpus(
    count: int = DEFAULT_COUNT,
    *,
    seed: int = DEFAULT_SEED,
    label: bool = True,
    plies: int = DEFAULT_PLIES,
    gnubg: Path | None = None,
    timeout: int = 60,
    progress: bool = True,
) -> dict:
    """Yaris korpusunu uretir ve (istege bagli) gnubg ile etiketler."""
    positions = generate_race_positions(count, seed=seed)
    corpus = {
        "version": RACE_CORPUS_VERSION,
        "kind": "race",
        "seed": seed,
        "plies": plies if label else 0,
        "pipRange": [MIN_PIPS, MAX_PIPS],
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
    referee = OC.ScoreAwareHintReferee(exe, context, plies=plies, timeout=timeout)

    rng = random.Random(seed ^ 0x5ACE)
    for index, position in enumerate(positions):
        if progress and index and index % 50 == 0:
            print("  etiketlendi %d/%d" % (index, len(positions)), flush=True)
        d1 = rng.randint(1, 6)
        d2 = rng.randint(1, 6)
        dice = [d1, d1, d1, d1] if d1 == d2 else [d1, d2]
        position["dice"] = dice
        opening_position = OC.OpeningPosition(
            name="race-%05d" % index,
            game_id=index,
            ply=0,
            board=list(position["board"]),
            turn=int(position["turn"]),
            dice=dice,
            white_off=int(position["whiteOff"]),
            black_off=int(position["blackOff"]),
            plan="purerace",
            opponent_plan="purerace",
            pair_index=-1,
            opening=False,
        )
        label_dict = OC.label_position(referee, opening_position)
        position["candidates"] = opening_position.candidates
        position["labels"] = {context.name: label_dict}
    return corpus


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Yaris korpusu uret (F8-15)")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--out", type=Path, default=Path(DEFAULT_OUT))
    parser.add_argument("--plies", type=int, default=DEFAULT_PLIES)
    parser.add_argument("--gnubg", type=Path, default=None)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--no-label", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    corpus = build_corpus(
        args.count,
        seed=args.seed,
        label=not args.no_label,
        plies=args.plies,
        gnubg=args.gnubg,
        timeout=args.timeout,
        progress=not args.quiet,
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
