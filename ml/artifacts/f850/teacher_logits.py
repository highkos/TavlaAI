"""F8-50.34: topluluk ogretmen logitlerini korpusun tum adaylari icin hesaplar.

Cikti: ``--out`` ile verilen ``.npy`` (float32, ``[toplam aday]``), korpusun
``x`` dizisiyle ayni sirada. Deger, uyelerin **ortalama policy_logit**'idir
(``er_paths.choose_ensemble`` ile ayni kural).

Kullanim::

    python ml/artifacts/f850/teacher_logits.py \
        --data ml/runs/f850/all_dagger6.npz \
        --model ml/runs/f850/P12_gammon/checkpoint.pt \
                ml/runs/f850/P13v_pilot/checkpoint.pt \
                ml/runs/f850/P13s1_gammon/checkpoint.pt \
        --out ml/runs/f850/ens3_logits.npy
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
    ap.add_argument("--model", type=Path, nargs="+", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--profile", default="large")
    ap.add_argument("--symmetry-mode", default="higgins-value")
    ap.add_argument("--chunk", type=int, default=8192)
    ap.add_argument("--device", default="cuda")
    args = ap.parse_args()

    import torch  # noqa: PLC0415

    import gnubg_distill  # noqa: PLC0415
    from model import VECTOR_SIZE, build_model  # noqa: PLC0415

    dataset = gnubg_distill.load_policy_dataset(args.data)
    x = np.asarray(dataset.x, dtype=np.float32)
    total = int(x.shape[0])
    print("korpus: %d pozisyon, %d aday" % (len(dataset), total), flush=True)

    device = torch.device(args.device if torch.cuda.is_available() else "cpu")
    models = []
    for path in args.model:
        model = build_model(
            VECTOR_SIZE,
            seed=0,
            output_version=2,
            profile=args.profile,
            symmetry=True,
            symmetry_mode=args.symmetry_mode,
        )
        payload = torch.load(str(path), map_location="cpu", weights_only=False)
        state = payload.get("model") if isinstance(payload, dict) else None
        if state is None:
            print("hata: checkpoint 'model' durumu icermiyor: %s" % path, file=sys.stderr)
            return 1
        model.load_state_dict(state, strict=False)
        model.to(device)
        model.eval()
        models.append(model)
        print("yuklendi: %s" % path, flush=True)

    out = np.zeros(total, dtype=np.float32)
    with torch.no_grad():
        for start in range(0, total, args.chunk):
            stop = min(start + args.chunk, total)
            xb = torch.from_numpy(x[start:stop]).to(device)
            acc = None
            for model in models:
                logit = model(xb)[1].reshape(-1).to(torch.float32)
                acc = logit if acc is None else acc + logit
            out[start:stop] = (acc / len(models)).to("cpu").numpy()
            if (start // args.chunk) % 100 == 0:
                print("[%d/%d]" % (stop, total), flush=True)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    np.save(str(args.out), out)
    meta = {
        "data": str(args.data),
        "models": [str(p) for p in args.model],
        "candidates": total,
        "positions": len(dataset),
        "rule": "mean policy_logit",
        "min": float(out.min()),
        "max": float(out.max()),
        "mean": float(out.mean()),
    }
    io.open(
        str(args.out) + ".json", "w", encoding="utf-8", newline="\n"
    ).write(json.dumps(meta, indent=1, ensure_ascii=True) + "\n")
    print(json.dumps(meta, indent=1, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())