"""Korpusun ilk N pozisyonunu ayri bir ``.npz`` olarak yazar.

F8-50.10 bellek testi icin: model **kucuk** bir kumeyi ezberleyebiliyor mu?
Ezberliyorsa kapasite yeterlidir ve kalan hata optimizasyon/genelleme
sorunudur; ezberleyemiyorsa kapasite duvardir.

Kullanim::

    python ml/artifacts/f850/subset_corpus.py --corpus IN.npz --limit 5000 --out OUT.npz
"""

from __future__ import annotations

import argparse
import json

import numpy as np


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--limit", type=int, required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    z = np.load(args.corpus, allow_pickle=True)
    offsets = np.asarray(z["offsets"], dtype=np.int64)
    n = int(offsets.shape[0] - 1)
    take = min(int(args.limit), n)
    if take <= 0:
        raise SystemExit("limit > 0 olmali")

    lo = int(offsets[0])
    hi = int(offsets[take])
    new_offsets = offsets[: take + 1] - lo

    out = {
        "x": np.asarray(z["x"][lo:hi], dtype=np.float32),
        "offsets": new_offsets.astype(np.int64),
        "best": np.asarray(z["best"][:take], dtype=np.int32),
        "y": np.asarray(z["y"][:take], dtype=np.float32),
        "cand_equity": np.asarray(z["cand_equity"][lo:hi], dtype=np.float32),
    }
    if "dist" in z.files:
        out["dist"] = np.asarray(z["dist"][:take], dtype=np.float32)
    if "meta" in z.files:
        out["meta"] = np.asarray(z["meta"])

    np.savez_compressed(args.out, **out)
    summary = {
        "source": args.corpus,
        "out": args.out,
        "positions": take,
        "candidates": int(hi - lo),
        "sourcePositions": n,
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
