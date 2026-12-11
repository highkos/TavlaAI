"""F8-43b: yakin gammon-yarisi bearoff pozisyon ureteci.

Asama A'nin ureteci rakibi 150-300 pip'e koyuyordu. Kalan basarisiz vaka
sp-01951'de rakip 100 pip'te (6'lik yigin 19-noktasinda) ve model hala
0,166 equity kaybediyor. Bu uretici 80-170 pip araligini kapatir.

Ayni sozlesme: sirada olan oyuncu kendi evinde (pip <= 60), rakibi
7-24 noktalarinda (temas yok), cift zarda zar dort elemanli yazilir.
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
    for _ in range(400):
        js = [rng.randint(jlo, jhi) for _ in range(15)]
        pip = sum(js)
        if lo <= pip <= hi:
            return js, pip
    return None, None


def _bearoff_pips(rng, max_pip):
    for _ in range(200):
        off = rng.randint(0, 10)
        left = 15 - off
        js = [rng.randint(1, 6) for _ in range(left)]
        pip = sum(js)
        if pip <= max_pip:
            return off, js, pip
    return None, None, None


def _dice(rng):
    d1 = rng.randint(1, 6)
    d2 = rng.randint(1, 6)
    return [d1, d1, d1, d1] if d1 == d2 else [d1, d2]


BANDS = {
    # ad: (rakip pip alt, rakip pip ust, sirada pip ust, j alt, j ust)
    "near": (80, 170, 60, 1, 11),
    "mid": (120, 220, 60, 1, 15),
}


def build(rng, turn, band):
    behind_lo, behind_hi, act_max, jlo, jhi = BANDS[band]
    bjs, bpip = _behind_pips(rng, behind_lo, behind_hi, jlo, jhi)
    if bjs is None:
        return None
    off, ajs, apip = _bearoff_pips(rng, act_max)
    if off is None:
        return None
    board = _empty_board()
    if turn == WHITE:
        for j in ajs:
            _place(board, 25 - j, 1, WHITE)
        for j in bjs:
            _place(board, j, 1, BLACK)
        white_off, black_off = off, 0
    else:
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
    return {"board": board, "turn": turn, "dice": _dice(rng),
            "whiteOff": white_off, "blackOff": black_off,
            "activePip": apip, "behindPip": bpip}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--near-share", type=float, default=0.6)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    out = []
    seen = set()
    guard = 0
    while len(out) < args.count and guard < args.count * 200:
        guard += 1
        turn = WHITE if rng.random() < 0.5 else BLACK
        band = "near" if rng.random() < args.near_share else "mid"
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
    print("yazildi %d -> %s" % (len(out), path))
    print("  sirada pip: min %d med %d max %d"
          % (min(apips), sorted(apips)[len(apips) // 2], max(apips)))
    print("  rakip pip: min %d med %d max %d"
          % (min(bpips), sorted(bpips)[len(bpips) // 2], max(bpips)))
    return 0


if __name__ == "__main__":
    sys.exit(main())