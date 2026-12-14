"""F8-50.3: kaybi terimlere ayirir (CE / distKL / valMSE / listKL / equity bias).

valCe tek basina model secmek icin yaniltici: ``--dist-weight 2.0`` ile en
agir terim ``dist`` ve hedef duzeltilince valCe'yi domine ediyor. Bu arac
ayni pozisyonlarda her terimi ayri ayri olcup karsilastirir.

Kullanim::

    python decompose.py --corpus ml/runs/f850/all_dagger3c_v2.npz \
        --limit 1500 --seed 11 \
        --model P4=ml/runs/f844/P4_gammon/checkpoint.pt \
        --model P5=ml/runs/f846/P5_gammon/checkpoint.pt \
        --model P6=ml/runs/f850/P6_gammon/checkpoint.pt \
        --out ml/runs/f850/decompose.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from gnubg_distill import PolicyDataset, load_policy_dataset  # noqa: E402
from model import VECTOR_SIZE, build_model  # noqa: E402
from equity import equity_from_exclusive  # noqa: E402

POLICY_TEMPERATURE = 0.1
LISTWISE_TEMPERATURE = 0.05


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
    model.eval()
    return model.to(device)


def equity_of_probs(probs: torch.Tensor) -> torch.Tensor:
    w = torch.tensor([1.0, 2.0, 3.0, -1.0, -2.0, -3.0], device=probs.device)
    return (probs * w).sum(dim=-1)


def decompose(model, ds: PolicyDataset, indices: np.ndarray, device, batch=64):
    counts = np.diff(np.asarray(ds.offsets, dtype=np.int64))
    ce_sum = hard_sum = kl_sum = vmse_sum = vbest_sum = vlist_sum = bias_sum = 0.0
    correct = 0
    total = int(indices.size)
    with torch.no_grad():
        for start in range(0, total, batch):
            sel = indices[start : start + batch]
            k = int(sel.size)
            wb = int(counts[sel].max())
            xb = np.zeros((k, wb, VECTOR_SIZE), dtype=np.float32)
            mb = np.zeros((k, wb), dtype=bool)
            eq = np.full((k, wb), np.nan, dtype=np.float32)
            for r, i in enumerate(sel):
                s = int(ds.offsets[i])
                n = int(counts[i])
                xb[r, :n] = ds.x[s : s + n]
                mb[r, :n] = True
                if ds.cand_equity is not None:
                    eq[r, :n] = ds.cand_equity[s : s + n]
            # Model adaylari **parti** boyutunda bekler: [k*wb, 221].
            xb_t = torch.from_numpy(xb).reshape(-1, VECTOR_SIZE).to(device)
            mb_t = torch.from_numpy(mb).to(device)
            eq_t = torch.from_numpy(eq).to(device)
            bb = torch.from_numpy(np.asarray(ds.best[sel], dtype=np.int64)).to(device)
            yt = torch.from_numpy(np.asarray(ds.y[sel], dtype=np.float32)).to(device)

            out = model(xb_t)
            probs = out[0].reshape(k, wb, -1)
            logits = out[1].reshape(k, wb).masked_fill(~mb_t, -1e9)

            labelled = mb_t & ~torch.isnan(eq_t)
            tgt_logits = torch.where(
                labelled, eq_t / POLICY_TEMPERATURE, torch.full_like(eq_t, -1e9)
            )
            log_tgt = F.log_softmax(tgt_logits, dim=1)
            log_pred = F.log_softmax(logits, dim=1)
            rows = (log_tgt.exp() * (log_tgt - log_pred)).sum(dim=1)
            valid = labelled.any(dim=1)
            ce_sum += float((rows * valid).sum().to("cpu"))
            hard_sum += float(F.cross_entropy(logits, bb).to("cpu")) * k

            pick = bb.view(-1, 1, 1).expand(-1, 1, probs.shape[-1])
            best_probs = probs.gather(1, pick).squeeze(1)
            vbest_sum += float(
                F.mse_loss(equity_of_probs(best_probs), yt, reduction="none").sum().to("cpu")
            )
            v_pred = equity_of_probs(probs)
            v_ok = mb_t & torch.isfinite(eq_t)
            vmse_sum += float(
                (F.mse_loss(v_pred[v_ok], eq_t[v_ok], reduction="none").sum()).to("cpu")
            )
            n_ok = int(v_ok.sum().to("cpu"))

            v_tgt_l = torch.where(
                v_ok, eq_t / LISTWISE_TEMPERATURE, torch.full_like(eq_t, -1e9)
            )
            v_pred_l = torch.where(
                v_ok, v_pred / LISTWISE_TEMPERATURE, torch.full_like(v_pred, -1e9)
            )
            lt = F.log_softmax(v_tgt_l, dim=1)
            lp = F.log_softmax(v_pred_l, dim=1)
            lrows = (lt.exp() * (lt - lp)).sum(dim=1)
            v_valid = v_ok.any(dim=1)
            vlist_sum += float((lrows * v_valid).sum().to("cpu"))

            if ds.dist is not None:
                dt = torch.from_numpy(np.asarray(ds.dist[sel], dtype=np.float32)).to(device)
                ok = torch.isfinite(dt).all(dim=1)
                if bool(ok.any()):
                    t = torch.nan_to_num(dt, nan=0.0)
                    t = t / t.sum(dim=1, keepdim=True).clamp_min(1e-9)
                    krows = F.kl_div(
                        torch.log(best_probs.clamp_min(1e-9)), t, reduction="none"
                    ).sum(dim=1)
                    kl_sum += float((krows * ok).sum().to("cpu"))

            bias_sum += float((equity_of_probs(best_probs) - yt).sum().to("cpu"))
            correct += int((torch.argmax(logits, dim=1) == bb).sum().to("cpu"))

    return {
        "positions": total,
        "ceHard": hard_sum / total,
        "ceList": ce_sum / total,
        "distKL": kl_sum / total,
        "valMSEBest": vbest_sum / total,
        "valMSECand": vmse_sum / max(1, n_ok),
        "listKL": vlist_sum / total,
        "bestProbsEqMinusY": bias_sum / total,
        "top1": correct / total,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--model", action="append", required=True, metavar="NAME=PATH")
    ap.add_argument("--limit", type=int, default=1500)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)

    device = torch.device(args.device)
    ds = load_policy_dataset(Path(args.corpus))
    rng = np.random.default_rng(args.seed)
    n = min(int(args.limit), len(ds))
    indices = np.sort(rng.choice(len(ds), size=n, replace=False))
    print(f"corpus    : {args.corpus} ({len(ds)} positions, using {n})")

    results = {}
    for spec in args.model:
        name, _, path = spec.partition("=")
        model = load_model(Path(path), device)
        r = decompose(model, ds, indices, device, batch=args.batch)
        results[name] = r
        print(
            f"{name:>6}  ceHard {r['ceHard']:.4f}  ceList {r['ceList']:.4f}  "
            f"distKL {r['distKL']:.4f}  valMSEBest {r['valMSEBest']:.5f}  "
            f"valMSECand {r['valMSECand']:.5f}  listKL {r['listKL']:.4f}  "
            f"bias {r['bestProbsEqMinusY']:+.4f}  top1 {r['top1']:.4f}"
        )
        del model
        if device.type == "cuda":
            torch.cuda.empty_cache()

    if args.out:
        Path(args.out).write_text(
            json.dumps({"corpus": args.corpus, "limit": n, "seed": args.seed,
                        "results": results}, indent=2),
            encoding="utf-8",
        )
        print(f"wrote     : {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())