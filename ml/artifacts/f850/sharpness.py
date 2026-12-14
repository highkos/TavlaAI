"""F8-50.6: hedef keskinligi ile model keskinligini pozisyon bazinda karsilastir.

F8-50.5 "oturtma acigi" gorunumunun gercek olup olmadigini test eder.
Hedef dagilim ``softmax(cand_equity / T)``; modelin ayni pozisyondaki
``p(best)`` degeri hedefin ``p(best)`` degerine esitse model hedefin
tavaninda demektir ve daha fazla egitim/adim bir sey kazandirmaz.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml"))

from gnubg_distill import load_policy_dataset  # noqa: E402
from model import VECTOR_SIZE, build_model  # noqa: E402


def load_model(path: Path, device: torch.device):
    state = torch.load(path, map_location="cpu")
    symmetry = False
    symmetry_mode = None
    if isinstance(state, dict):
        symmetry = bool(state.get("symmetry", False))
        symmetry_mode = state.get("symmetryMode")
        if "model" in state:
            state = state["model"]
    if symmetry_mode is None:
        symmetry_mode = "basis"
    model = build_model(
        VECTOR_SIZE, output_version=2, profile="large",
        symmetry=symmetry, symmetry_mode=symmetry_mode,
    )
    state = {k: v for k, v in state.items() if not k.startswith("rank_head.")}
    model.load_state_dict(state)
    model.to(device).eval()
    return model


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--model", action="append", required=True, help="AD=PATH")
    ap.add_argument("--limit", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--temperature", type=float, default=0.1)
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    device = torch.device(args.device)
    ds = load_policy_dataset(args.corpus)
    n = len(ds)
    rng = np.random.default_rng(args.seed)
    idx = np.sort(rng.choice(n, size=min(args.limit, n), replace=False))

    eq_all = np.asarray(ds.cand_equity, dtype=np.float64)
    off = np.asarray(ds.offsets)
    x_all = np.asarray(ds.x, dtype=np.float32)

    tgt_p, tgt_ent, tgt_gap = [], [], []
    for i in idx:
        a, b = int(off[i]), int(off[i + 1])
        e = eq_all[a:b]
        m = ~np.isnan(e)
        if m.sum() < 2:
            continue
        e = e[m]
        w = np.exp((e - e.max()) / args.temperature)
        w /= w.sum()
        tgt_p.append(float(w.max()))
        tgt_ent.append(float(-(w * np.log(w + 1e-12)).sum()))
        s = np.sort(e)[::-1]
        tgt_gap.append(float(s[0] - s[1]))
    tgt_p = np.array(tgt_p)
    tgt_ent = np.array(tgt_ent)
    tgt_gap = np.array(tgt_gap)

    report = {
        "corpus": str(args.corpus),
        "limit": int(len(tgt_p)),
        "temperature": args.temperature,
        "target": {
            "top1ProbMean": round(float(tgt_p.mean()), 6),
            "top1ProbMedian": round(float(np.median(tgt_p)), 6),
            "entropyMean": round(float(tgt_ent.mean()), 6),
            "gapMean": round(float(tgt_gap.mean()), 6),
            "gapMedian": round(float(np.median(tgt_gap)), 6),
        },
        "models": {},
    }

    for spec in args.model:
        name, _, path = spec.partition("=")
        model = load_model(Path(path), device)
        rows = []
        with torch.no_grad():
            for i in idx:
                a, b = int(off[i]), int(off[i + 1])
                e = eq_all[a:b]
                m = ~np.isnan(e)
                if m.sum() < 2:
                    continue
                xb = torch.from_numpy(x_all[a:b].reshape(-1, VECTOR_SIZE)).to(device)
                out = model(xb)
                logits = out[1].reshape(1, -1)[0]
                logits = logits.masked_fill(~torch.from_numpy(m).to(device), -1e9)
                p = torch.softmax(logits, dim=0).cpu().numpy()
                best = int(np.nanargmax(e))
                rows.append((float(p[best]), int(np.argmax(p)) == best))
        pm = np.array([r[0] for r in rows])
        acc = np.array([r[1] for r in rows], dtype=np.float64)
        report["models"][name] = {
            "top1ProbMean": round(float(pm.mean()), 6),
            "top1ProbMedian": round(float(np.median(pm)), 6),
            "argmaxMatch": round(float(acc.mean()), 6),
            "ratioToTarget": round(float(pm.mean() / tgt_p.mean()), 6),
        }
        print(
            "%-10s p(best)=%.4f  argmax=%.4f  hedefe oran=%.3f"
            % (name, pm.mean(), acc.mean(), pm.mean() / tgt_p.mean())
        )

    print(
        "hedef      p(best)=%.4f  entropi=%.4f  gap=%.4f"
        % (tgt_p.mean(), tgt_ent.mean(), tgt_gap.mean())
    )
    if args.out:
        args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print("wrote     :", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())