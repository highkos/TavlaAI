"""F8-49.4: egitim korpusunda (in-sample) ve disinda (out-of-sample) ER.

Amac: modelin hatasi **etiketten** mi, **genellemeden** mi, yoksa **kapasite
ve ozellikten** mi geliyor?

* In-sample ER ~ out-of-sample ER ise model etiketlerini bile tam oturtamiyor
  -> kapasite/ozellik siniri. Daha fazla veri veya daha derin etiket bos.
* In-sample ER << out-of-sample ER ise asiri ogrenme var -> daha fazla veri
  veya duzenlilestirme gerekir.

Etiketler npz icinde hazir (``cand_equity``), gnubg gerekmez.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml"))

import gnubg_er  # noqa: E402


def _er(model, z, limit, seed):
    x = np.asarray(z["x"], dtype=np.float32)
    eq = np.asarray(z["cand_equity"], dtype=np.float64)
    off = np.asarray(z["offsets"])
    n = len(off) - 1
    rng = np.random.default_rng(seed)
    idx = np.sort(rng.choice(n, size=min(limit, n), replace=False))
    scorer = gnubg_er.OnnxScorer(model, intra_op_threads=4)
    # 3,7M aday tek partide 19 GB'a cikiyor; parca parca ilerle.
    vals = np.empty(x.shape[0], dtype=np.float64)
    step = 200000
    for a in range(0, x.shape[0], step):
        b = min(a + step, x.shape[0])
        vals[a:b] = np.asarray(scorer.values(list(x[a:b])), dtype=np.float64)
    regrets = []
    exact = 0
    masked = 0
    total = 0
    for i in idx:
        a, b = int(off[i]), int(off[i + 1])
        ref = eq[a:b]
        if np.all(np.isnan(ref)):
            continue
        total += 1
        col = int(np.argmax(vals[a:b]))
        exact += int(col == int(np.nanargmax(ref)))
        if np.isnan(ref[col]):
            # Model maskeli (etiketlenmemis) bir aday secti: egitim kaybi bu
            # adaylari gordugu icin bu bir hatadir, ama buyuklugu olculemez.
            masked += 1
            continue
        regrets.append(float(np.nanmax(ref) - ref[col]))
    return {
        "positions": total,
        "erVisible": round(float(np.mean(regrets)), 6) if regrets else None,
        "erVisiblePositions": len(regrets),
        "maskedChoiceRate": round(masked / float(total), 6),
        "exactMatchRate": round(exact / float(total), 6),
        "max": round(float(np.max(regrets)), 6) if regrets else None,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", type=Path, default=ROOT / "ml/runs/f843/all_dagger3c.npz")
    ap.add_argument("--limit", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--models", nargs="*", default=None)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    models = args.models or [
        str(ROOT / "ml/runs/f844/P4_gammon/model.onnx"),
        str(ROOT / "ml/runs/f846/P5_gammon/model.onnx"),
    ]
    z = np.load(args.corpus, allow_pickle=True)
    report = {"corpus": str(args.corpus), "limit": args.limit, "models": {}}
    for path in models:
        p = Path(path)
        if not p.exists():
            report["models"][p.parent.name] = {"missing": str(p)}
            continue
        report["models"][p.parent.name] = _er(p, z, args.limit, args.seed)
    text = json.dumps(report, indent=2, sort_keys=True)
    print(text)
    out = args.out or (Path(__file__).resolve().parent / "insample_er.json")
    out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())