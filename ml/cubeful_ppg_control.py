"""Kontrol: kup acik ppg'de her iki taraf da gnubg ise ppg ~0 cikmali."""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for _p in (str(HERE), str(HERE.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np  # noqa: E402

import cubeful_ppg as cp  # noqa: E402
import gnubg_er  # noqa: E402
import vs_gnubg  # noqa: E402

PAIRS = int(sys.argv[1]) if len(sys.argv) > 1 else 100
SEED = 2026
PLIES = 2

exe = gnubg_er.find_gnubg()
session = cp.CubeGnubgSession(exe, plies=PLIES, timeout=300)
choose = cp._gnubg_chooser_cubeful(session, PLIES)
cube_double = lambda board, turn, cv, co, wo=0, bo=0: cp._gnubg_cube_double(session, board, turn, cv, co)
cube_take = lambda board, turn, dv, wo=0, bo=0: cp._gnubg_cube_take(session, board, turn, dv)

scores = []
for pair in range(PAIRS):
    rng = np.random.default_rng([SEED, pair])
    dice_seq = vs_gnubg._dice_sequence(rng, cp.DEFAULT_MAX_PLIES)
    for our_side in (1, -1):
        result = cp.play_cubeful_game(
            dice_seq=dice_seq,
            our_side=our_side,
            our_choose=choose,
            gnubg_choose=choose,
            our_cube_double=cube_double,
            our_cube_take=cube_take,
            gnubg_cube_double=cube_double,
            gnubg_cube_take=cube_take,
            max_plies=cp.DEFAULT_MAX_PLIES,
            allow_unfinished=True,
        )
        scores.append(float(result["score"]))
    if (pair + 1) % 10 == 0:
        print("%d/%d cift, ppg %.4f" % (pair + 1, PAIRS, float(np.mean(scores))), flush=True)
print("SONUC n=%d ppg=%.4f" % (len(scores), float(np.mean(scores))))