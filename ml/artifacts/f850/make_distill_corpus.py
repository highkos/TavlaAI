"""F8-50.34: topluluk ogretmen logitlerini korpusa ``cand_3t`` sutunu olarak yazar.

Cikti korpus ``--data`` ile ayni satirlari tasir; tek fark ``cand_3t``
sutununun ogretmen logitlerinin ``--scale`` ile olceklenmis hali olmasidir.
``--scale`` = ``policy_temperature`` olarak kullanilir: egitim
``--target-source 3t --policy-temperature T`` ile cagrildiginda hedef
``softmax(ogretmen_logit / T)`` olur, yani ogretmenin **kendi** dagilimi.

``cand_equity`` (deger kafasi) ve ``dist`` (6 sinifli dagilim) **degismez**.

Kullanim::

    python ml/artifacts/f850/make_distill_corpus.py \
        --data ml/runs/f850/all_dagger6.npz \
        --logits ml/runs/f850/ens3_logits.npy \
        --out ml/runs/f850/all_dagger6_ens3.npz \
        --scale 0.05
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

import numpy as np


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--logits", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--scale", type=float, default=0.05)
    args = ap.parse_args()

    if args.scale <= 0:
        print("hata: --scale > 0 olmali", file=sys.stderr)
        return 1

    logits = np.asarray(np.load(str(args.logits)), dtype=np.float32)
    with np.load(str(args.data), allow_pickle=False) as data:
        payload = {key: data[key] for key in data.files}

    total = int(payload["x"].shape[0])
    if logits.shape != (total,):
        print(
            "hata: logit uzunlugu %s, korpus aday sayisi %d"
            % (logits.shape, total),
            file=sys.stderr,
        )
        return 1

    payload["cand_3t"] = (logits * np.float32(args.scale)).astype(np.float32)

    meta = {}
    if "meta" in payload:
        raw = payload["meta"]
        text = str(raw.item()) if raw.shape == () else str(raw)
        meta = json.loads(text) if text else {}
    meta["teacher"] = {
        "logits": str(args.logits),
        "scale": args.scale,
        "rule": "mean policy_logit",
    }
    payload["meta"] = np.asarray(json.dumps(meta, sort_keys=True))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(str(args.out), **payload)
    print(
        json.dumps(
            {
                "out": str(args.out),
                "positions": int(payload["offsets"].shape[0]) - 1,
                "candidates": total,
                "scale": args.scale,
                "cand_3t_min": float(payload["cand_3t"].min()),
                "cand_3t_max": float(payload["cand_3t"].max()),
            },
            indent=1,
            ensure_ascii=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())