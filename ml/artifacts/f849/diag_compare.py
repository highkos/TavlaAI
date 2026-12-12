"""F8-49.3: ayni pozisyonlarda 2-ply vs 3-ply etiket karsilastirmasi.

Uc etiket kumesi de **ayni** 1000 pozisyon uzerinde:

``probe_eval.npz``
    ``eval_afterstates(plies=2)`` -- tam kapsama, maskeleme yok. ER metriginin
    referansi budur (``value_diag.DEFAULT_PLIES = 2``).
``diag_2ply.npz``
    ``hint --plies 2`` -- egitimin kullandigi etiket; adaylarin bir kismi maskeli.
``diag_3ply.npz``
    ``hint --plies 3`` -- 878/1000 pozisyon, adaylarin bir kismi maskeli.

Olculen sayilar:

``labelCeiling2``
    2-ply hint etiketlerinin 2-ply eval referansina karsi ER'si. Kusursuz bir
    taklitcinin ulasabilecegi taban. P5'in korpus ER'si buna esitse model
    etiket tavanina dayanmistir ve daha fazla egitim bosadir.
``labelCeiling3``
    Ayni sey 3-ply hint etiketleri icin. Tavan gercekten yukseliyor mu?
``models.*.erVsEval2``
    P4/P5'in deger kafasi argmax'inin eval referansina karsi ER'si.

Aday listeleri kumeler arasinda **farkli** (3-ply daha dar), bu yuzden butun
eslestirme aday vektoru anahtari uzerinden yapilir; sutun indeksleri ortak
degildir. Maskeli adaylarin equity'si NaN'dir ve ``nanargmax``/``nanmax``
kullanilir.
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


def _cand_keys(x):
    """Her aday vektoru icin kararli bir anahtar (float32 baytlari)."""
    return [row.tobytes() for row in np.ascontiguousarray(x, dtype=np.float32)]


def _split(z):
    """``(keys, equity)`` listelerini pozisyon basina ayirir."""
    keys = _cand_keys(np.asarray(z["x"], dtype=np.float32))
    eq = np.asarray(z["cand_equity"], dtype=np.float64)
    off = np.asarray(z["offsets"])
    return [(keys[int(off[i]) : int(off[i + 1])], eq[int(off[i]) : int(off[i + 1])])
            for i in range(len(off) - 1)]


def _match_subsets(small, big):
    """``small[r]`` hangi ``big[i]``'nin alt kumesi? Tek eslesme sart."""
    index = {}
    for i, (keys, _) in enumerate(big):
        for k in keys:
            index.setdefault(k, []).append(i)
    out = []
    for keys, _ in small:
        if not keys:
            out.append(-1)
            continue
        counts = {}
        for k in keys:
            for i in index.get(k, ()):
                counts[i] = counts.get(i, 0) + 1
        hits = [i for i, c in counts.items() if c == len(keys)]
        out.append(hits[0] if len(hits) == 1 else -1)
    return out


def _model_choice(model, x, offsets):
    """Deger kafasi argmax'i (perspective=turn, ``value`` yolu)."""
    scorer = gnubg_er.OnnxScorer(model, intra_op_threads=4)
    vals = np.asarray(scorer.values(list(x)), dtype=np.float64)
    return np.asarray(
        [int(np.argmax(vals[offsets[i] : offsets[i + 1]])) for i in range(len(offsets) - 1)],
        dtype=np.int64,
    )


def _ceiling(hint_pos, pairs, ref_pos):
    """Hint seciminin eval referansina karsi ortalama regret'i."""
    vals = []
    for r, i in pairs:
        keys, eq = hint_pos[r]
        if np.all(np.isnan(eq)):
            continue
        best = int(np.nanargmax(eq))
        try:
            col = ref_pos[i][0].index(keys[best])
        except ValueError:
            continue
        ref = ref_pos[i][1]
        vals.append(float(ref.max() - ref[col]))
    return (float(np.mean(vals)) if vals else float("nan")), len(vals)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, default=Path(__file__).resolve().parent)
    ap.add_argument("--models", nargs="*", default=None)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    d = args.dir
    models = args.models or [
        str(ROOT / "ml/runs/f844/P4_gammon/model.onnx"),
        str(ROOT / "ml/runs/f846/P5_gammon/model.onnx"),
    ]

    ref = np.load(d / "probe_eval.npz", allow_pickle=True)
    h2 = np.load(d / "diag_2ply.npz", allow_pickle=True)
    h3 = np.load(d / "diag_3ply.npz", allow_pickle=True)

    ref_pos = _split(ref)
    h2_pos = _split(h2)
    h3_pos = _split(h3)

    same2 = sum(1 for a, b in zip(ref_pos, h2_pos) if a[0] == b[0])
    map3 = _match_subsets(h3_pos, ref_pos)
    pairs3 = [(r, i) for r, i in enumerate(map3) if i >= 0]
    pairs2 = [(r, r) for r in range(len(ref_pos))]

    report = {
        "positions": {
            "eval": len(ref_pos),
            "hint2": len(h2_pos),
            "hint3": len(h3_pos),
            "hint3Matched": len(pairs3),
            "hint2SameCandidateSet": same2,
        },
        "candidates": {
            "eval": int(ref["x"].shape[0]),
            "hint2": int(h2["x"].shape[0]),
            "hint3": int(h3["x"].shape[0]),
        },
        "maskedRate": {
            "hint2": round(float(np.mean([np.isnan(e[1]).mean() for e in h2_pos])), 6),
            "hint3": round(float(np.mean([np.isnan(e[1]).mean() for e in h3_pos])), 6),
        },
    }

    c2, n2 = _ceiling(h2_pos, pairs2, ref_pos)
    report["labelCeiling2"] = round(c2, 6)
    report["labelCeiling2Positions"] = n2
    if pairs3:
        c3, n3 = _ceiling(h3_pos, pairs3, ref_pos)
        report["labelCeiling3"] = round(c3, 6)
        report["labelCeiling3Positions"] = n3
        c2s, n2s = _ceiling(h2_pos, pairs3, ref_pos)
        report["labelCeiling2OnSame"] = round(c2s, 6)
        report["labelCeiling2OnSamePositions"] = n2s
        agree = 0
        total = 0
        for r, i in pairs3:
            k3, e3 = h3_pos[r]
            k2, e2 = h2_pos[i]
            if np.all(np.isnan(e3)) or np.all(np.isnan(e2)):
                continue
            total += 1
            agree += int(k3[int(np.nanargmax(e3))] == k2[int(np.nanargmax(e2))])
        report["bestMoveAgreement2v3"] = round(agree / float(total), 6) if total else None
        report["bestMoveAgreementPositions"] = total

    model_block = {}
    for path in models:
        p = Path(path)
        if not p.exists():
            model_block[p.parent.name] = {"missing": str(p)}
            continue
        choice = _model_choice(p, np.asarray(ref["x"], dtype=np.float32), ref["offsets"])
        entry = {
            "erVsEval2": round(
                float(np.mean([ref_pos[i][1].max() - ref_pos[i][1][int(choice[i])]
                               for i in range(len(ref_pos))])),
                6,
            )
        }
        for tag, hint_pos, pairs in (("Hint2", h2_pos, pairs2), ("Hint3", h3_pos, pairs3)):
            vals = []
            for r, i in pairs:
                keys, eq = hint_pos[r]
                try:
                    col = keys.index(ref_pos[i][0][int(choice[i])])
                except ValueError:
                    continue
                if np.isnan(eq[col]):
                    continue
                vals.append(float(np.nanmax(eq) - eq[col]))
            if vals:
                entry["erVs" + tag] = round(float(np.mean(vals)), 6)
                entry["erVs" + tag + "Positions"] = len(vals)
        model_block[p.parent.name] = entry
    report["models"] = model_block

    text = json.dumps(report, indent=2, sort_keys=True)
    print(text)
    out = args.out or (d / "diag_compare.json")
    out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())