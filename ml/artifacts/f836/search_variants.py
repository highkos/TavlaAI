"""F8-36: 1-ply arama varyantlari -- max yanliligi mi, hedef uyusmazligi mi?

F8-35 (Kol B yeniden olcumu) 1-ply aramanin politika kafasini
gecemedigini ve acigin deger kafasi duzeldikce **buyudugunu** gosterdi
(HV32 +0,0033 -> J +0,0038 -> L +0,0055). search1 ER'si deger
kafasindan bagimsiz olarak ~0,010-0,012 bandinda kaliyor.

Iki rakip aciklama var:

A) **Max yanliligi (winner's curse).** `max_o V_o(o)` ~20 gurultulu
   tahminin maksimumu; yukari yanli. Deger kafasi duzeldikce gurultu
   azalir ama max yanliligi kalir.
B) **Hedef uyusmazligi.** Deger kafasi afterstate equity'si ile
   egitiliyor; 1-ply baska bir buyukluk hesaplar.

Bu betik A'yi test eder: max yerine **politika kafasi** ile secilen
yanit, ya da politika agirlikli **beklenti** kullanilir. Politika
kafasi deger kafasindan daha iyi (0,0058 vs 0,0073), yani yanit
secimini o yaparsa max yanliligi buyuk olcude kalkar.

Varyantlar (hepsi `V1(a) = -E_zar[ ... ]`):

- `search1`   : `max_o V_o(o)`                    (mevcut, F8-35)
- `search1p`  : `V_o(argmax_o logit_o)`           (politika secer)
- `search1m`  : `sum_o p_o V_o(o)`                (politika agirlikli)
- `search1avg`: `mean_o V_o(o)`                   (duz ortalama, kontrol)

Kullanim:
    python ml/runs/f836/search_variants.py --model <onnx> --out <json>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml"))

import corpus2  # noqa: E402
import er_paths  # noqa: E402
import gnubg_er  # noqa: E402
import value_diag  # noqa: E402
from tools import reference_gen as refgen  # noqa: E402

VARIANTS = ("search1", "search1p", "search1m", "search1avg")


def _vectors(states, perspective):
    return [gnubg_er.vectorize(b, w, k, perspective=perspective) for (b, w, k) in states]


def variant_values(scorer, case):
    """Tum varyantlar icin aday basina 1-ply deger."""
    turn = int(case["turn"])
    opponent = -turn
    candidates = [(a["board"], a["whiteOff"], a["blackOff"]) for a in case["afterStates"]]

    own_values = scorer.values(_vectors(candidates, opponent))

    flat_vectors = []
    flat_exact = []
    spans = []
    for (board, white_off, black_off) in candidates:
        per_roll = []
        for (d1, d2) in er_paths.DICE_ROLLS:
            dice = [d1, d1, d1, d1] if d1 == d2 else [d1, d2]
            max_steps, states = refgen.legal_after_states(
                board, opponent, dice, white_off, black_off
            )
            if max_steps == 0 or not states:
                per_roll.append((-1, -1))
                continue
            ordered = sorted(states)
            start = len(flat_vectors)
            flat_vectors.extend(_vectors(ordered, opponent))
            for (b, w, k) in ordered:
                flat_exact.append(er_paths.terminal_equity(b, w, k, opponent))
            per_roll.append((start, len(flat_vectors)))
        spans.append(per_roll)

    flat_values = scorer.values(flat_vectors) if flat_vectors else []
    flat_logits = scorer.logits(flat_vectors) if flat_vectors else []

    out = {name: [] for name in VARIANTS}
    for index, per_roll in enumerate(spans):
        totals = {name: 0.0 for name in VARIANTS}
        for roll, (start, end) in enumerate(per_roll):
            weight = er_paths.DICE_WEIGHTS[roll]
            if start < 0:
                for name in VARIANTS:
                    totals[name] += weight * own_values[index]
                continue
            vals = [
                flat_exact[j] if flat_exact[j] is not None else flat_values[j]
                for j in range(start, end)
            ]
            logits = flat_logits[start:end]
            top = max(range(len(vals)), key=lambda j: logits[j])
            peak = max(logits)
            exps = [pow(2.718281828459045, l - peak) for l in logits]
            z = sum(exps)
            probs = [e / z for e in exps]
            totals["search1"] += weight * max(vals)
            totals["search1p"] += weight * vals[top]
            totals["search1m"] += weight * sum(p * v for p, v in zip(probs, vals))
            totals["search1avg"] += weight * (sum(vals) / float(len(vals)))
        for name in VARIANTS:
            out[name].append(-totals[name] / float(er_paths.DICE_WEIGHT_SUM))

    for index, (board, white_off, black_off) in enumerate(candidates):
        exact = er_paths.terminal_equity(board, white_off, black_off, turn)
        if exact is not None:
            for name in VARIANTS:
                out[name][index] = exact
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--corpus", default=str(ROOT / "ml/artifacts/reference_corpus_v3.json"))
    ap.add_argument("--cache", default=str(ROOT / "ml/runs/f832/ref_v3_all.json"))
    ap.add_argument("--split", default="all")
    ap.add_argument("--out", default=None)
    ap.add_argument("--samples", type=int, default=4000)
    args = ap.parse_args()

    corpus = json.load(open(args.corpus, encoding="utf-8"))
    cases = corpus2.select_cases(corpus, args.split)
    ref = value_diag.load_reference(Path(args.cache), cases)
    if ref is None:
        raise SystemExit("referans onbellegi uyusmuyor: %s" % args.cache)
    equities, best = ref

    scorer = gnubg_er.OnnxScorer(Path(args.model))
    names = ("policy", "value") + VARIANTS
    losses = {n: [] for n in names}
    matches = {n: 0 for n in names}
    phases = []

    for i, (case, eq, bi) in enumerate(zip(cases, equities, best), start=1):
        phases.append(str(case.get("phase", "?")))
        v_turn, _ = value_diag.afterstate_values(scorer, case)
        variants = variant_values(scorer, case)
        chosen = {
            "policy": er_paths.choose_policy(scorer, case),
            "value": value_diag.argmax(v_turn),
        }
        for name in VARIANTS:
            chosen[name] = value_diag.argmax(variants[name])
        for name, idx in chosen.items():
            losses[name].append(eq[bi] - eq[idx])
            if idx == bi:
                matches[name] += 1
        if i % 100 == 0:
            print("[%d/%d]" % (i, len(cases)), file=sys.stderr)

    report = {"model": args.model, "caseCount": len(cases), "paths": {}}
    for name in names:
        summary = er_paths._summarize_path(name, losses[name], phases, {}, 0)
        payload = summary.to_dict()
        payload["exactMatchRate"] = round(matches[name] / float(len(cases)), 6)
        report["paths"][name] = payload
    report["perCase"] = {k: [round(v, 9) for v in losses[k]] for k in names}

    for name in names:
        p = report["paths"][name]
        print("%-11s ER=%.6f [%.6f, %.6f] tam=%.3f bar=%.6f contact=%.6f race=%.6f"
              % (name, p["mean"], p["ciLow"], p["ciHigh"], p["exactMatchRate"],
                 p["phaseMeans"]["bar"], p["phaseMeans"]["contact"],
                 p["phaseMeans"]["race"]))

    print()
    for name in VARIANTS:
        d = value_diag.paired_difference(losses[name], losses["policy"], samples=args.samples)
        report.setdefault("paired", {})["%s_vs_policy" % name] = d
        print("%-11s vs policy %+.6f [%+.6f, %+.6f] %s"
              % (name, d["mean"], d["ciLow"], d["ciHigh"], d["better"]))

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)
        print("yazildi: %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
