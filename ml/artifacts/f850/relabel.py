"""F8-50: korpusu ``eval_afterstates(plies=2)`` ile yeniden etiketle.

Iki kusur birden duzeltilir:

1. **Maskeleme.** ``hint`` yalnizca kendi gordugu hamleler icin equity
   dondurur; ``all_dagger3c.npz``'de adaylarin %64'u ``nan``. ``eval_afterstates``
   butun afterstate'leri tek cagrida degerlendirir, yani kapsama tam.
2. **Dagilim perspektifi (F8-50.1).** ``label_policy_positions`` dagilimi
   ``int(turn)`` ile, yani afterstate'te hamleyi yapana **bir kez daha** sira
   vererek okuyordu. Bu yasal olmayan pozisyonun equity'si dogru olandan
   sistematik olarak ~+0,25 yuksek. Burada dagilim ``-turn`` ile okunur ve
   mover bakis acisina cevrilir.

Pozisyonlar **yeniden uretilmez**: 221 boyutlu vektor (nokta basina tas
sayilari + bar + toplanan + pip) tamamen tersinirdir, bu yuzden ayni
pozisyonlar vektorden geri kurulur. Boylece tek degisken etiketleyici olur.

Cikti semasi girdiyle ayni: ``x``, ``offsets``, ``best``, ``cand_equity``,
``y``, ``dist``, ``meta``. ``x`` degismeden kopyalanir.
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

import equity  # noqa: E402
import gnubg_er  # noqa: E402


def _count(f0: float, f1: float, f2: float, f3: float) -> int:
    """Nokta basina tas sayisi: ``n = f0 + 2*f1 + f2 + 2*f3``."""
    return int(round(f0 + 2.0 * f1 + f2 + 2.0 * f3))


def unvectorize(vec) -> tuple[list[int], int, int]:
    """221 boyutlu vektoru ``(board, whiteOff, blackOff)`` haline getirir.

    ``perspective=+1`` varsayilir: "aktif" oyuncu beyazdir. Vektor
    (aynalama, renk degistirme, perspektif cevirme) altinda degismez, bu
    yuzden hangi perspektifin secildigi onemli degil -- sonuc ayni
    pozisyonun aynasi ve equity'ler birebir ayni cikar.
    """
    v = np.asarray(vec, dtype=np.float64)
    white_n = [0] * 25
    black_n = [0] * 25
    for j in range(1, 25):
        base = 4 * (j - 1)
        a = gnubg_er.ACTIVE_OFFSET + base
        o = gnubg_er.OPP_OFFSET + base
        white_n[25 - j] = _count(v[a], v[a + 1], v[a + 2], v[a + 3])
        black_n[25 - j] = _count(v[o], v[o + 1], v[o + 2], v[o + 3])
    board = [0] * 26
    board[0] = int(round(v[gnubg_er.ACTIVE_BAR] * 2.0))
    board[25] = -int(round(v[gnubg_er.OPP_BAR] * 2.0))
    for point in range(1, 25):
        board[point] = white_n[point] - black_n[point]
    white_off = int(round(v[gnubg_er.ACTIVE_OFF] * 15.0))
    black_off = int(round(v[gnubg_er.OPP_OFF] * 15.0))
    return board, white_off, black_off


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--shards", type=int, default=1)
    ap.add_argument("--shard-index", type=int, default=0)
    ap.add_argument("--plies", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--limit", type=int, default=0, help="0 = hepsi (hiz olcumu icin)")
    ap.add_argument("--gnubg", type=Path, default=None)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    data = np.load(args.corpus, allow_pickle=True)
    x_all = data["x"]
    off_all = data["offsets"]
    n_pos = len(off_all) - 1

    if args.shards > 1:
        size = int(math.ceil(n_pos / args.shards))
        lo = args.shard_index * size
        hi = min(n_pos, lo + size)
    else:
        lo, hi = 0, n_pos
    if args.limit > 0:
        hi = min(hi, lo + args.limit)

    exe = Path(args.gnubg) if args.gnubg else gnubg_er.find_gnubg()
    session = gnubg_er.GnubgSession(
        exe, plies=args.plies, timeout=args.timeout, persistent=True
    )

    xs: list[np.ndarray] = []
    offsets = [0]
    best: list[int] = []
    cand_equity: list[float] = []
    y: list[float] = []
    dist: list[list[float]] = []
    skipped: list[dict] = []
    t0 = time.time()

    for i in range(lo, hi):
        a, b = int(off_all[i]), int(off_all[i + 1])
        rows = x_all[a:b]
        boards = [unvectorize(r)[0] for r in rows]
        try:
            tables = session.eval_afterstates(boards, -1, dists=False)
        except Exception as exc:  # gnubg hatasi: pozisyon atlanir
            skipped.append({"index": i, "reason": type(exc).__name__ + ": " + str(exc)})
            continue
        eq = [-gnubg_er._equity_at(t, args.plies) for t in tables]
        if not eq:
            skipped.append({"index": i, "reason": "bos equity"})
            continue
        bi = int(np.argmax(eq))
        try:
            raw = session.eval_afterstates([boards[bi]], -1, dists=True)[0].get(
                "static" if args.plies == 0 else str(args.plies)
            )
        except Exception as exc:
            skipped.append(
                {"index": i, "reason": "dagilim: " + type(exc).__name__ + ": " + str(exc)}
            )
            continue
        if raw is None:
            skipped.append({"index": i, "reason": "dagilim anahtari yok"})
            continue
        xs.append(np.asarray(rows, dtype=np.float32))
        offsets.append(offsets[-1] + len(rows))
        cand_equity.extend(float(v) for v in eq)
        best.append(bi)
        y.append(float(eq[bi]))
        dist.append(
            [float(v) for v in equity.flip_f32(np.asarray(raw, dtype=np.float32))]
        )
        done = len(best)
        if not args.quiet and done % 25 == 0:
            print(
                "[%d/%d] %.3f s/poz" % (done, hi - lo, (time.time() - t0) / done),
                file=sys.stderr,
                flush=True,
            )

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
        dist=np.asarray(dist, dtype=np.float32),
        meta=np.array(
            json.dumps(
                {
                    "kind": "policy",
                    "source": "eval_afterstates",
                    "distPerspective": "mover",
                    "plies": args.plies,
                    "labeled": len(best),
                    "skipped": len(skipped),
                    "shards": args.shards,
                    "shardIndex": args.shard_index,
                    "range": [lo, hi],
                }
            )
        ),
    )
    report = {
        "corpus": str(args.corpus),
        "range": [lo, hi],
        "positions": hi - lo,
        "labeled": len(best),
        "skipped": len(skipped),
        "candidates": int(x.shape[0]),
        "candidatesMean": round(float(x.shape[0]) / len(best), 4),
        "maskedCandidateRate": float(np.isnan(np.asarray(cand_equity)).mean()),
        "seconds": round(time.time() - t0, 1),
        "secondsPerPosition": round((time.time() - t0) / max(1, hi - lo), 3),
        "skipReasons": skipped[:20],
    }
    if args.json:
        args.json.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())