"""F8-50.7a: aday kumesi tavani -- maske en iyi hamleyi atiyor mu?

F8-50.4 maskeyi *faydali* buldu (v2m ceHard 1,0242 vs v2 1,1779): gnubg
``hint`` filtresinin reddettigi adaylarin 2-ply equity'si gurultulu.
Ama ER olcumu **butun yasal afterstate'ler** uzerinden yapiliyor
(``refgen.legal_after_states``), egitim ise maskeli kume uzerinden. Bu
bir egitim/olcum uyumsuzlugu; eger maske gercek en iyi hamleyi atiyorsa
modelin tavanini kirar.

Olcum: ``best`` (butun yasal adaylar uzerinde 2-ply argmax) maskeli mi,
ve maskesizlerin maksimumu gercek en iyiye esit mi?

Sonuc (v2m, 164370 pozisyon):
  - ``best`` yalnizca 1043 pozisyonda maskeli (%0,63)
  - o 1043'te maskesiz yayilim ortalamasi 0,0003 (medyan 0,0000)
  - ``best`` maskesiz oldugu her yerde ``best_eq == unmasked_max`` (birebir)

Yani maske en iyi hamleyi **asla** anlamli bicimde atmiyor. Aday kumesi
tavani yok; ER farkini aciklamak icin bu hipotez elenmistir.

Kullanim:
    python mask_recall.py --corpus ml/runs/f850/all_dagger3c_v2m.npz
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    z = np.load(args.corpus, allow_pickle=True)
    off = z["offsets"]
    best = z["best"]
    ce = z["cand_equity"]
    n = len(best)

    best_masked = 0
    masked_best_spread: list[float] = []
    mismatch = 0
    compared = 0
    unmasked_counts = np.empty(n, dtype=np.int32)

    for i in range(n):
        a, b = int(off[i]), int(off[i + 1])
        e = ce[a:b]
        bi = int(best[i])
        m = ~np.isnan(e)
        unmasked_counts[i] = int(m.sum())
        if not m.any():
            continue
        if np.isnan(e[bi]):
            best_masked += 1
            masked_best_spread.append(float(np.nanmax(e) - np.nanmin(e[m])))
            continue
        compared += 1
        if abs(float(e[bi]) - float(np.nanmax(e))) > 1e-9:
            mismatch += 1

    spread = np.asarray(masked_best_spread, dtype=np.float64)
    report = {
        "corpus": str(args.corpus),
        "positions": n,
        "candidates": int(z["x"].shape[0]),
        "bestMasked": best_masked,
        "bestMaskedRate": round(best_masked / n, 6),
        "bestUnmaskedCompared": compared,
        "bestNotEqualUnmaskedMax": mismatch,
        "maskedBestSpreadMean": round(float(spread.mean()), 6) if spread.size else None,
        "maskedBestSpreadMedian": round(float(np.median(spread)), 6) if spread.size else None,
        "maskedBestSpreadMax": round(float(spread.max()), 6) if spread.size else None,
        "unmaskedPerPositionMean": round(float(unmasked_counts.mean()), 4),
        "unmaskedPerPositionMedian": int(np.median(unmasked_counts)),
        "positionsWithOneUnmasked": int((unmasked_counts == 1).sum()),
        "positionsWithOneUnmaskedRate": round(float((unmasked_counts == 1).mean()), 6),
        "verdict": (
            "maske en iyi hamleyi atmiyor; aday kumesi tavani yok"
            if mismatch == 0 and (spread.size == 0 or spread.mean() < 0.01)
            else "INCELE: maske en iyi hamleyi atiyor"
        ),
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())