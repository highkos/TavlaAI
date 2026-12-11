"""F8-43: gammon-yarisi bearoff pozisyon ureteci.

F8-42, uc korpusta da (all.npz, all_dagger.npz, all_dagger2.npz) **tek bir**
bearoff pozisyonu bulamadi; burada rakip 200 pip'in otesindedir. Bearoff
pozisyonlarinda rakibin pip medyani 31, p99'u 97, en buyugu 193. Basarisiz
uc vaka ise 270-275 pip. Yani model o bolgeyi hic gormedi.

Bu uretici o bolgeyi dogrudan kurar: sirada olan oyuncu kendi evinde
(pip <= 60), rakibi 7-18 noktalarinda (pip >= 200), arada temas yok.
Pozisyonlar kurulduktan sonra gnubg 2-ply ile etiketlenir.
"""

import argparse
import json
import random
import sys
from pathlib import Path

WHITE, BLACK = 1, -1


def _empty_board():
    return [0] * 26


def _place(board, point, count, colour):
    board[point] += count * colour


def _behind_pips(rng, lo, hi, jlo, jhi):
    """Rakibin 15 tasini ``jlo``-``jhi`` mesafesine dagitir; pip [lo, hi].

    Mesafe ``j`` sirada olan oyuncunun kendi bear-off'una gore olculur, yani
    rakip 1-18 araliginda serbesttir; 18 * 15 = 270 pip'e kadar cikabilir.
    """
    for _ in range(400):
        js = [rng.randint(jlo, jhi) for _ in range(15)]
        pip = sum(js)
        if lo <= pip <= hi:
            return js, pip
    return None, None


def _bearoff_pips(rng, max_pip):
    """Sirada olan oyuncunun kalan taslarini 1-6 mesafesine dagitir."""
    for _ in range(200):
        off = rng.randint(0, 10)
        left = 15 - off
        js = [rng.randint(1, 6) for _ in range(left)]
        pip = sum(js)
        if pip <= max_pip:
            return off, js, pip
    return None, None, None


def _dice(rng):
    return [rng.randint(1, 6), rng.randint(1, 6)]


BANDS = {
    # ad: (rakip pip alt, rakip pip ust, sirada pip ust, j alt, j ust)
    "tight": (200, 300, 60, 12, 18),
    "extreme": (250, 300, 60, 16, 18),
    "wide": (150, 300, 70, 1, 18),
}


def build(rng, turn, band):
    """Tek pozisyon uretir. ``turn`` sirada olan oyuncudur."""
    behind_lo, behind_hi, act_max, jlo, jhi = BANDS[band]
    bjs, bpip = _behind_pips(rng, behind_lo, behind_hi, jlo, jhi)
    if bjs is None:
        return None
    off, ajs, apip = _bearoff_pips(rng, act_max)
    if off is None:
        return None

    board = _empty_board()
    if turn == WHITE:
        # Beyaz evi 19-24; siyah 1-18 (j = point).
        for j in ajs:
            _place(board, 25 - j, 1, WHITE)
        for j in bjs:
            _place(board, j, 1, BLACK)
        white_off, black_off = off, 0
    else:
        # Siyah evi 1-6; beyaz 7-24 (j = 25 - point).
        for j in ajs:
            _place(board, j, 1, BLACK)
        for j in bjs:
            _place(board, 25 - j, 1, WHITE)
        white_off, black_off = 0, off

    if sum(c for c in board if c > 0) + white_off != 15:
        return None
    if sum(-c for c in board if c < 0) + black_off != 15:
        return None
    for point in range(1, 25):
        if board[point] > 0 and board[point] < 0:
            return None
    return {
        "board": board,
        "turn": turn,
        "dice": _dice(rng),
        "whiteOff": white_off,
        "blackOff": black_off,
        "activePip": apip,
        "behindPip": bpip,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=20261214)
    ap.add_argument("--tight-share", type=float, default=0.55)
    ap.add_argument("--extreme-share", type=float, default=0.15)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    rng = random.Random(args.seed)
    out = []
    seen = set()
    guard = 0
    while len(out) < args.count and guard < args.count * 200:
        guard += 1
        turn = WHITE if rng.random() < 0.5 else BLACK
        u = rng.random()
        if u < args.tight_share:
            band = "tight"
        elif u < args.tight_share + args.extreme_share:
            band = "extreme"
        else:
            band = "wide"
        pos = build(rng, turn, band)
        if pos is None:
            continue
        key = (tuple(pos["board"]), pos["turn"], tuple(pos["dice"]),
               pos["whiteOff"], pos["blackOff"])
        if key in seen:
            continue
        seen.add(key)
        out.append(pos)

    payload = [[p["board"], p["turn"], p["dice"], p["whiteOff"], p["blackOff"]]
               for p in out]
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")

    apips = [p["activePip"] for p in out]
    bpips = [p["behindPip"] for p in out]
    tight_n = sum(1 for p in out if p["behindPip"] >= 200 and p["activePip"] <= 60)
    print("yazildi %d -> %s" % (len(out), path))
    print("  sikica (rakip>=200, sirada<=60): %d (%.1f%%)"
          % (tight_n, 100.0 * tight_n / max(1, len(out))))
    print("  sirada pip: min %d med %d max %d"
          % (min(apips), sorted(apips)[len(apips) // 2], max(apips)))
    print("  rakip pip: min %d med %d max %d"
          % (min(bpips), sorted(bpips)[len(bpips) // 2], max(bpips)))
    return 0


if __name__ == "__main__":
    sys.exit(main())