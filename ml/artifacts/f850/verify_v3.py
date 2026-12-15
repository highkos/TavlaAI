"""F8-50.13: yeni korpusu (v3) eski korpusla (v2m) karsilastirarak dogrula.

Kontroller:
  * `maskedCandidateRate` gercekten 0 mi (maskenin kalktigi)
  * `dist` hala mover perspektifinde mi (F8-50.1 regresyonu)
  * `best` eski korpusla ayni mi (etiketleyici ayni argmax'i secmeli)
  * `y` ve `cand_equity` eski etiketlerle ne kadar uyusuyor
  * pozisyon/aday sayilari

Kullanim::

    python verify_v3.py --old ml/runs/f850/all_dagger3c_v2m.npz \
        --new ml/runs/f850/all_dagger3c_v3.npz
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np


def dist_equity(dist: np.ndarray) -> np.ndarray:
    """6-sinifli dagilimdan beklenen equity (mover perspektifi)."""
    return (
        dist[:, 0] * 1.0
        + dist[:, 1] * 2.0
        + dist[:, 2] * 3.0
        - dist[:, 3] * 1.0
        - dist[:, 4] * 2.0
        - dist[:, 5] * 3.0
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", type=Path, required=True)
    ap.add_argument("--new", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    old = np.load(args.old, allow_pickle=True)
    new = np.load(args.new, allow_pickle=True)

    rep: dict[str, object] = {}
    for tag, d in (("old", old), ("new", new)):
        ce = d["cand_equity"]
        dist = d["dist"]
        y = d["y"]
        de = dist_equity(dist)
        rep[tag] = {
            "positions": int(len(d["best"])),
            "candidates": int(ce.size),
            "candidatesMean": round(float(ce.size) / max(1, len(d["best"])), 4),
            "maskedCandidateRate": round(float(np.isnan(ce).mean()), 6),
            "distVsYMeanAbs": round(float(np.abs(de - y).mean()), 6),
            "distVsYCorr": round(float(np.corrcoef(de, y)[0, 1]), 8),
            "distRowSumMax": round(float(np.abs(dist.sum(axis=1) - 1.0).max()), 8),
            "distMin": round(float(dist.min()), 8),
            "meta": json.loads(str(d["meta"])) if "meta" in d else None,
        }

    # Ayni pozisyon sayisinda birebir karsilastirma.
    n = min(len(old["best"]), len(new["best"]))
    same_best = int((old["best"][:n] == new["best"][:n]).sum())
    x_same = bool(np.array_equal(old["x"], new["x"])) if old["x"].shape == new["x"].shape else False
    rep["compare"] = {
        "positionsCompared": int(n),
        "bestAgree": same_best,
        "bestAgreeRate": round(same_best / max(1, n), 6),
        "xIdentical": x_same,
        "yMeanAbsDiff": round(float(np.abs(old["y"][:n] - new["y"][:n]).mean()), 6),
        "yMaxAbsDiff": round(float(np.abs(old["y"][:n] - new["y"][:n]).max()), 6),
    }

    # Eski korpusta NaN olan adaylarin yeni korpustaki etiketleri.
    old_ce = old["cand_equity"]
    new_ce = new["cand_equity"]
    if old_ce.size == new_ce.size:
        was_nan = np.isnan(old_ce)
        rep["unmasked"] = {
            "count": int(was_nan.sum()),
            "newNaN": int(np.isnan(new_ce[was_nan]).sum()),
            "newEquityMean": round(float(np.nanmean(new_ce[was_nan])), 6),
            "newEquityMin": round(float(np.nanmin(new_ce[was_nan])), 6),
            "newEquityMax": round(float(np.nanmax(new_ce[was_nan])), 6),
        }
        both = ~was_nan & ~np.isnan(new_ce)
        rep["relabelled"] = {
            "count": int(both.sum()),
            "meanAbsDiff": round(float(np.abs(old_ce[both] - new_ce[both]).mean()), 6),
            "maxAbsDiff": round(float(np.abs(old_ce[both] - new_ce[both]).max()), 6),
        }

    text = json.dumps(rep, indent=2, ensure_ascii=True)
    print(text)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
