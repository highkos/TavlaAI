"""F8-50: paralel yeniden etiketleme shard'larini tek korpusta birlestir.

Girdi: ``ml/runs/f850/shards/shard_NN.npz`` (relabel.py ciktisi).
Cikti: tek npz, ``all_dagger3c.npz`` ile ayni sema.

Shard'lar pozisyon sirasini korur (shard i, [i*size, (i+1)*size) araligi),
bu yuzden birlestirme sirasi onemlidir: dosya adina gore siralanir.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shards-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--source", default="ml\\runs\\f843\\all_dagger3c.npz")
    args = ap.parse_args()

    files = sorted(args.shards_dir.glob("shard_*.npz"))
    if not files:
        print("[hata] shard bulunamadi: %s" % args.shards_dir, file=sys.stderr)
        return 2

    xs: list[np.ndarray] = []
    best: list[np.ndarray] = []
    y: list[np.ndarray] = []
    dist: list[np.ndarray] = []
    cand: list[np.ndarray] = []
    offsets = [0]
    per_shard: list[dict] = []
    total = 0
    cand_total = 0

    for path in files:
        d = np.load(path, allow_pickle=True)
        n = len(d["best"])
        xs.append(d["x"])
        best.append(d["best"])
        y.append(d["y"])
        dist.append(d["dist"])
        cand.append(d["cand_equity"])
        # offsets are in candidate units, so the base is the running candidate
        # total, not the running position total.
        offsets.extend(int(v) + cand_total for v in d["offsets"][1:])
        total += n
        cand_total += int(d["x"].shape[0])
        per_shard.append(
            {
                "file": path.name,
                "positions": n,
                "candidates": int(d["x"].shape[0]),
                "range": json.loads(str(d["meta"])).get("range"),
            }
        )

    x = np.concatenate(xs, axis=0)
    best_a = np.concatenate(best, axis=0)
    y_a = np.concatenate(y, axis=0)
    dist_a = np.concatenate(dist, axis=0)
    cand_a = np.concatenate(cand, axis=0)
    offsets_a = np.asarray(offsets, dtype=np.int64)

    assert len(offsets_a) == total + 1, (len(offsets_a), total)
    assert offsets_a[-1] == x.shape[0], (offsets_a[-1], x.shape[0])
    assert dist_a.shape == (total, 6), dist_a.shape
    assert cand_a.shape[0] == x.shape[0], (cand_a.shape, x.shape)

    np.savez_compressed(
        args.out,
        x=x,
        offsets=offsets_a,
        best=best_a,
        y=y_a,
        dist=dist_a,
        cand_equity=cand_a,
        meta=np.array(
            json.dumps(
                {
                    "kind": "policy",
                    "merged": True,
                    "source": args.source,
                    "relabeled": True,
                    "distPerspective": "mover",
                    "plies": 2,
                    "labeled": total,
                    "shards": len(files),
                    "shardFiles": [p.name for p in files],
                    "shardLabeled": [s["positions"] for s in per_shard],
                },
                sort_keys=True,
            )
        ),
    )

    report = {
        "out": str(args.out),
        "shards": len(files),
        "positions": total,
        "candidates": int(x.shape[0]),
        "candidatesMean": round(float(x.shape[0]) / total, 4),
        "maskedCandidateRate": float(np.isnan(cand_a).mean()),
        "distRowSumMaxDev": float(np.abs(dist_a.sum(axis=1) - 1.0).max()),
        "distNegative": int((dist_a < 0).sum()),
        "distVsYMeanAbs": float(np.abs(dist_a @ np.array([1, 2, 3, -1, -2, -3], dtype=np.float32) - y_a).mean()),
        "perShard": per_shard,
    }
    if args.json:
        args.json.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())