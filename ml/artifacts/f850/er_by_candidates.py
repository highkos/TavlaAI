"""F8-50.7b: ER kaybi aday sayisina mi bagli?

Liste bazli hedef, aday sayisi buyudukce seyrelir. Eger modelin hatasi
yuksek-adayli pozisyonlarda yogunlasiyorsa, sorun hedefin seyrelmesidir
(ve cozum aday sayisina gore agirliklandirmadir). Eger hata aday
sayisindan bagimsizsa, sorun baska yerdedir.

Kullanim:
    python er_by_candidates.py --er er_P5_1000.json --selfplay selfplay_eval.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--er", type=Path, required=True)
    ap.add_argument("--selfplay", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    er = json.loads(args.er.read_text(encoding="utf-8"))
    sp = json.loads(args.selfplay.read_text(encoding="utf-8"))
    ncand = {c["name"]: len(c["afterStates"]) for c in sp["cases"]}

    rows = []
    for c in er["perCase"]:
        k = ncand.get(c["name"])
        if k is None:
            continue
        rows.append((k, float(c["loss"]), c["phase"], c["exact"]))
    if not rows:
        print("[hata] eslesen vaka yok", flush=True)
        return 2

    k = np.asarray([r[0] for r in rows], dtype=np.float64)
    loss = np.asarray([r[1] for r in rows], dtype=np.float64)
    exact = np.asarray([1.0 if r[3] else 0.0 for r in rows], dtype=np.float64)

    # aday sayisina gore kovalar
    edges = [1, 2, 4, 8, 16, 32, 64, 10**9]
    buckets = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (k >= lo) & (k < hi)
        if not m.any():
            continue
        buckets.append({
            "range": "%d-%s" % (lo, "inf" if hi > 10**8 else str(hi - 1)),
            "cases": int(m.sum()),
            "shareOfCases": round(float(m.mean()), 4),
            "erMean": round(float(loss[m].mean()), 6),
            "shareOfLoss": round(float(loss[m].sum() / loss.sum()), 4) if loss.sum() else 0.0,
            "exactRate": round(float(exact[m].mean()), 4),
        })

    # korelasyon
    def _pearson(a: np.ndarray, b: np.ndarray) -> float:
        if a.std() == 0 or b.std() == 0:
            return float("nan")
        return float(np.corrcoef(a, b)[0, 1])

    def _spearman(a: np.ndarray, b: np.ndarray) -> float:
        ra = np.argsort(np.argsort(a)).astype(np.float64)
        rb = np.argsort(np.argsort(b)).astype(np.float64)
        return _pearson(ra, rb)

    report = {
        "er": str(args.er),
        "cases": len(rows),
        "candidatesMean": round(float(k.mean()), 3),
        "candidatesMedian": int(np.median(k)),
        "erMean": round(float(loss.mean()), 6),
        "exactRate": round(float(exact.mean()), 4),
        "pearsonCandidatesLoss": round(_pearson(k, loss), 4),
        "spearmanCandidatesLoss": round(_spearman(k, loss), 4),
        "pearsonCandidatesExact": round(_pearson(k, exact), 4),
        "buckets": buckets,
    }
    print(json.dumps(report, indent=2, sort_keys=True))
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())