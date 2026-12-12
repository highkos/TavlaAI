"""F8-49.2: ``eval_afterstates(plies=2)`` ile etiketleme -- hiz ve kapsama.

Neden: ``hint --plies 3`` iki sorun cikardi (F8-49.1):

* 1000 pozisyonun 122'si atlandi ve atlananlar tam olarak **aday sayisi
  yuksek** (contact) pozisyonlar -- 3-ply ``hint`` 60 sn zaman asimina
  takiliyor. Kalan kume race/bearoff'a yanli, yani karsilastirma gecersiz.
* ``hint`` yalnizca en iyi 10 hamleyi dondurur; adaylarin %62'si kayiptan
  cikar (``maskedCandidateRate``).

``eval_afterstates(plies=2)`` tek gnubg cagrisinda **butun** afterstate'leri
degerlendirir. gnubg'nin ply tanimi geregi bu, 3-ply chequerplay degerine
esdegerdir (3-ply ``hint`` = her aday icin 2-ply ``eval``) ve ER metriginin
kullandigi referansin ta kendisidir (``value_diag.DEFAULT_PLIES = 2``).

Bu betik bir dilimi etiketler: ``--shard-index``/``--shards`` ile paralel.
Cikti ``.npz``: ``x`` (aday vektorleri), ``offsets``, ``best``, ``cand_equity``
(hepsi sonlu -- maskeleme yok), ``y`` (en iyi equity).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml"))

import gnubg_distill as gd  # noqa: E402
import gnubg_er  # noqa: E402
import phase_corpus  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--positions-file", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--shards", type=int, default=1)
    ap.add_argument("--shard-index", type=int, default=0)
    ap.add_argument("--plies", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--gnubg", type=Path, default=None)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument(
        "--no-persistent",
        action="store_true",
        help="kalici gnubg surecini kapat (varsayilan: acik, value_diag ile ayni yol)",
    )
    args = ap.parse_args()

    all_positions = phase_corpus.read_positions_file(args.positions_file)
    if args.shards > 1:
        size = int(math.ceil(len(all_positions) / args.shards))
        positions = all_positions[args.shard_index * size : (args.shard_index + 1) * size]
    else:
        positions = all_positions

    exe = Path(args.gnubg) if args.gnubg else gnubg_er.find_gnubg()
    session = gnubg_er.GnubgSession(
        exe, plies=args.plies, timeout=args.timeout, persistent=not args.no_persistent
    )

    xs: list[np.ndarray] = []
    offsets = [0]
    best: list[int] = []
    cand_equity: list[float] = []
    y: list[float] = []
    skipped: list[dict] = []
    t0 = time.time()

    for i, (board, turn, dice, wo, bo) in enumerate(positions, start=1):
        case = gd.afterstate_case(board, turn, dice, wo, bo)
        if case is None:
            skipped.append({"index": i, "reason": "yasal afterstate yok"})
            continue
        states = [(a["board"], a["whiteOff"], a["blackOff"]) for a in case["afterStates"]]
        try:
            tables = session.eval_afterstates([s[0] for s in states], -int(turn))
        except Exception as exc:  # gnubg hatasi: pozisyon atlanir
            skipped.append({"index": i, "reason": type(exc).__name__ + ": " + str(exc)})
            continue
        eq = [-gnubg_er._equity_at(t, args.plies) for t in tables]
        if not eq:
            skipped.append({"index": i, "reason": "bos equity"})
            continue
        vecs = np.array(
            [gnubg_er.vectorize(b, w, k, perspective=int(turn)) for (b, w, k) in states],
            dtype=np.float32,
        )
        xs.append(vecs)
        offsets.append(offsets[-1] + len(vecs))
        cand_equity.extend(float(v) for v in eq)
        bi = int(np.argmax(eq))
        best.append(bi)
        y.append(float(eq[bi]))
        if i % 25 == 0:
            print("[%d/%d] %.2f s/poz" % (i, len(positions), (time.time() - t0) / i),
                  file=sys.stderr, flush=True)

    session.close()

    if not xs:
        print("[hata] hic pozisyon etiketlenemedi", file=sys.stderr)
        return 2

    x = np.concatenate(xs, axis=0)
    np.savez_compressed(
        args.out,
        x=x,
        offsets=np.asarray(offsets, dtype=np.int64),
        best=np.asarray(best, dtype=np.int32),
        cand_equity=np.asarray(cand_equity, dtype=np.float32),
        y=np.asarray(y, dtype=np.float32),
        meta=np.array(
            json.dumps(
                {
                    "kind": "policy",
                    "source": "eval_afterstates",
                    "plies": args.plies,
                    "labeled": len(best),
                    "skipped": len(skipped),
                    "shards": args.shards,
                    "shardIndex": args.shard_index,
                }
            )
        ),
    )
    report = {
        "positions": len(positions),
        "labeled": len(best),
        "skipped": len(skipped),
        "candidates": int(x.shape[0]),
        "candidatesMean": round(float(x.shape[0]) / len(best), 4),
        "seconds": round(time.time() - t0, 1),
        "secondsPerPosition": round((time.time() - t0) / len(positions), 3),
        "plies": args.plies,
        "skipReasons": skipped[:20],
    }
    if args.json:
        args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
