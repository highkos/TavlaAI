"""F8-47: val.npz ER'si neden referans korpusun yarisina esit?

Ayni model (P4) iki kumede 1.94x farkli ER veriyor:
  val.npz (kendi korpusunun dogrulama bolmesi)  n=16381  ER=0.003082
  referans korpus v3 (headline)                 n=1000   ER=0.005994

Iki aciklama:
  H1 faz karisimi -- val.npz'de kolay fazlar (bearoff/race) fazla.
  H2 dagilim/zorluk -- ayni fazda bile val.npz daha kolay.

Test: val.npz'nin faz-bazli ER'sini referans korpusun faz karisimiyla
agirliklandir. Sonuc 0.005994'e yaklasirsa H1, 0.003'e yakin kalirsa H2.
"""
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "ml"))

import gnubg_distill  # noqa: E402
import phase_corpus  # noqa: E402

import phase_experts  # noqa: E402
from model import build_model  # noqa: E402

import torch  # noqa: E402

CKPT = os.path.join(ROOT, "ml", "runs", "f844", "P4_gammon", "checkpoint.pt")
VAL = os.path.join(ROOT, "ml", "runs", "f847", "val.npz")
REF = os.path.join(ROOT, "ml", "artifacts", "reference_corpus_v3.json")
OUT = os.path.join(ROOT, "ml", "runs", "f847", "phase_er.json")

PHASES = ("contact", "bar", "bearoff", "race", "closed")


def per_position_er(model, dataset, device="cpu", batch=64):
    counts = np.diff(np.asarray(dataset.offsets, dtype=np.int64))
    starts = np.asarray(dataset.offsets[:-1], dtype=np.int64)
    flat = np.asarray(dataset.x, dtype=np.float32)
    y = np.asarray(dataset.y, dtype=np.float32)
    cand = np.asarray(dataset.cand_equity, dtype=np.float32)

    n = len(dataset)
    er = np.full(n, np.nan, dtype=np.float64)
    hit = np.zeros(n, dtype=bool)
    model.eval()
    model.to(device)
    with torch.no_grad():
        for off in range(0, n, batch):
            sel = np.arange(off, min(off + batch, n))
            k = int(sel.size)
            width = int(counts[sel].max())
            xb = np.zeros((k, width, flat.shape[1]), dtype=np.float32)
            mb = np.zeros((k, width), dtype=bool)
            for row, idx in enumerate(sel):
                s = int(starts[idx])
                c = int(counts[idx])
                xb[row, :c] = flat[s : s + c]
                mb[row, :c] = True
            out = model(torch.from_numpy(xb).reshape(-1, flat.shape[1]).to(device))
            logits = out[1].reshape(k, width).masked_fill(
                ~torch.from_numpy(mb).to(device), -1e9
            )
            chosen = torch.argmax(logits, dim=1).to("cpu").numpy()
            for row, idx in enumerate(sel):
                s = int(starts[idx])
                eq = cand[s + int(chosen[row])]
                if np.isfinite(eq):
                    er[idx] = float(y[idx]) - float(eq)
                    hit[idx] = True
    return er, hit


def main():
    ds = gnubg_distill.load_policy_dataset(VAL)
    print("val.npz: %d pozisyon" % len(ds))
    phases = np.asarray(phase_corpus.position_phases(ds), dtype=object)

    model = build_model(
        output_version=2, profile="large", symmetry=True,
        symmetry_mode="higgins-value",
    )
    info = phase_experts.load_warm_start(model, CKPT)
    print("checkpoint: missing=%d unexpected=%d" % (
        len(info["missing"]), len(info["unexpected"])))
    er, hit = per_position_er(model, ds)

    ref = json.load(open(REF, encoding="utf-8"))
    ref_counts = ref["phaseCounts"]
    ref_total = float(sum(ref_counts.values()))
    ref_share = {k: v / ref_total for k, v in ref_counts.items()}

    rows = {}
    for ph in PHASES:
        m = (phases == ph) & hit
        v = er[m]
        rows[ph] = {
            "n": int(m.sum()),
            "share": float(m.sum() / max(1, int(hit.sum()))),
            "er": float(v.mean()) if v.size else None,
            "se": float(v.std(ddof=1) / np.sqrt(v.size)) if v.size > 1 else None,
        }
    overall = float(er[hit].mean())
    print("val.npz ER = %.6f (n=%d)" % (overall, int(hit.sum())))
    for ph in PHASES:
        r = rows[ph]
        print("  %-8s n=%6d share=%.3f ER=%s SE=%s" % (
            ph, r["n"], r["share"],
            "%.6f" % r["er"] if r["er"] is not None else "-",
            "%.6f" % r["se"] if r["se"] is not None else "-"))

    # H1 testi: val.npz faz-bazli ER'yi referans karisimiyla agirliklandir.
    num = 0.0
    den = 0.0
    for ph, share in ref_share.items():
        r = rows.get(ph)
        if r is None or r["er"] is None:
            print("UYARI: %s referansta var, val.npz'de yok" % ph)
            continue
        num += share * r["er"]
        den += share
    reweighted = num / den if den else float("nan")
    print("")
    print("referans karisimi: %s" % {k: round(v, 3) for k, v in ref_share.items()})
    print("yeniden agirliklandirilmis ER = %.6f" % reweighted)
    print("olculen referans ER            = 0.005994")
    print("ham val.npz ER                 = %.6f" % overall)

    payload = {
        "valEr": overall,
        "valPositions": int(hit.sum()),
        "byPhase": rows,
        "referenceShare": ref_share,
        "reweightedEr": reweighted,
        "referenceEr": 0.005994,
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("yazildi: %s" % OUT)


if __name__ == "__main__":
    main()