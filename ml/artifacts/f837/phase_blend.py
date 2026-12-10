"""F8-37: faz basina siralama karisimi -- disarida ornekleme.

F8-37 taramasi optimal karisim agirliginin fazla **sistematik** degistigini
gosterdi (Kol L: bar 0,3 / contact 0,6 / yaris 0,9; Kol J: bar 0,0 /
contact 0,7 / yaris 0,5). Tek bir `w = 0,9` bar ve contact'ta minimumun
uzaginda kaliyor.

Bu betik iki sey yapar:

1. **Dogrulama:** faz etiketleri C# `BoardPhaseClassifier` ile ayni mi?
2. **Disarida ornekleme:** faz agirliklarini `cal` uzerinde **fit eder**,
   `test` uzerinde **degerlendirir**. Agirliklar ayni vakalar uzerinde
   secilirse kazanc sisirilir; tek durust protokol budur.

Kullanim:
    python ml/runs/f837/phase_blend.py --model <onnx> --out <json>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml"))

import corpus2  # noqa: E402
import gnubg_er  # noqa: E402
import value_diag  # noqa: E402

WEIGHTS = [round(i / 10.0, 1) for i in range(11)]
FLAT = 0.9


def classify(board, turn):
    """C# `BoardPhaseClassifier` ile ayni tanim (bar > temas/yaris)."""
    if board[0] > 0 or board[25] < 0:
        return "bar"
    return "contact" if gnubg_er.is_contact(board) else "race"


def case_losses(scorer, cases, equities, best):
    """Her vaka icin {agirlik: kayip} ve faz etiketi."""
    rows = []
    for case, eq, bi in zip(cases, equities, best):
        v_turn, _ = value_diag.afterstate_values(scorer, case)
        logits = value_diag.afterstate_logits(scorer, case)
        losses = {}
        for w in WEIGHTS:
            chosen = value_diag.argmax(value_diag.rank_blend(logits, v_turn, w))
            losses[w] = eq[bi] - eq[chosen]
        rows.append((str(case.get("phase", "?")), losses))
    return rows


def fit_weights(rows):
    """Faz basina ortalama kaybi minimize eden agirlik."""
    out = {}
    for phase in ("bar", "contact", "race"):
        sub = [r for r in rows if r[0] == phase]
        if not sub:
            continue
        means = {w: sum(r[1][w] for r in sub) / len(sub) for w in WEIGHTS}
        out[phase] = min(means, key=lambda w: (means[w], w))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--corpus", default=str(ROOT / "ml/artifacts/reference_corpus_v3.json"))
    ap.add_argument("--cache", default=str(ROOT / "ml/runs/f832/ref_v3_all.json"))
    ap.add_argument("--fit-split", default="cal")
    ap.add_argument("--eval-split", default="test")
    ap.add_argument("--out", default=None)
    ap.add_argument("--samples", type=int, default=4000)
    args = ap.parse_args()

    corpus = json.load(open(args.corpus, encoding="utf-8"))
    scorer = gnubg_er.OnnxScorer(Path(args.model))

    all_cases = corpus2.select_cases(corpus, "all")
    ref = value_diag.load_reference(Path(args.cache), all_cases)
    if ref is None:
        raise SystemExit("referans onbellegi uyusmuyor: %s" % args.cache)
    by_name = {str(c["name"]): i for i, c in enumerate(all_cases)}

    def load(split):
        cases = corpus2.select_cases(corpus, split)
        idx = [by_name[str(c["name"])] for c in cases]
        return cases, [ref[0][i] for i in idx], [ref[1][i] for i in idx]

    fit_cases, fit_eq, fit_best = load(args.fit_split)
    ev_cases, ev_eq, ev_best = load(args.eval_split)

    mismatched = sum(
        1 for c in fit_cases + ev_cases
        if classify(c["board"], int(c["turn"])) != str(c.get("phase", "?"))
    )
    print("faz etiketi uyusmazligi: %d / %d" % (mismatched, len(fit_cases) + len(ev_cases)))
    if mismatched:
        raise SystemExit("faz etiketleri C# siniflandiricisiyla uyusmuyor")

    fit_rows = case_losses(scorer, fit_cases, fit_eq, fit_best)
    weights = fit_weights(fit_rows)
    print("fit (%s, n=%d): %s" % (args.fit_split, len(fit_rows),
                                  {k: v for k, v in sorted(weights.items())}))

    ev_rows = case_losses(scorer, ev_cases, ev_eq, ev_best)
    n = len(ev_rows)
    flat = [r[1][FLAT] for r in ev_rows]
    aware = [r[1][weights.get(r[0], FLAT)] for r in ev_rows]
    pure = [r[1][1.0] for r in ev_rows]

    report = {
        "model": args.model,
        "fitSplit": args.fit_split,
        "evalSplit": args.eval_split,
        "fitCount": len(fit_rows),
        "evalCount": n,
        "weights": {k: v for k, v in sorted(weights.items())},
        "flat": FLAT,
        "er": {
            "phaseAware": round(sum(aware) / n, 6),
            "flat": round(sum(flat) / n, 6),
            "policy": round(sum(pure) / n, 6),
        },
        "paired": {},
    }

    print()
    print("  degerlendirme (%s, n=%d)" % (args.eval_split, n))
    for name in ("phaseAware", "flat", "policy"):
        print("  %-11s %.6f" % (name, report["er"][name]))

    print()
    for name, a, b in (("phaseAware", aware, flat), ("phaseAware", aware, pure),
                       ("flat", flat, pure)):
        d = value_diag.paired_difference(a, b, samples=args.samples)
        key = "%s_vs_%s" % (name, "flat" if b is flat else "policy")
        report["paired"][key] = d
        print("%-11s vs %-6s %+.6f [%+.6f, %+.6f] %s"
              % (name, key.split("_vs_")[1], d["mean"], d["ciLow"], d["ciHigh"],
                 d["better"]))

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)
        print("yazildi: %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
