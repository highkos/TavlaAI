"""F8-50.18 -- ER olcum gucu: gnubg 0/1-ply + modeller + topluluk, tek geciste.

Neden. ``ply_ceiling.py`` gnubg'nin kendi 0-ply seciminin 2-ply referansina
karsi ER'sini 0,003251 verdi -- P8'in 0,003906'sindan **iyi**. Ama esli
bootstrap anlamli degil (GA [-0,001629, +0,000235]).

Sebep olcum gucu: 1000 vakada esli farklarin standart sapmasi ~0,015, yani
MDE ~0,0013. Bes kaldirac da 0,0001-0,0007 arasi etki uretti; hepsi esigin
altinda. "Anlamli degil" sonuclari etkisizlik kaniti degil, aracin zayifligi.

Bu betik tek gnubg gecisinde hem gnubg 0/1-ply secimlerini hem modelleri hem
toplulugu hem oracle'i ayni vakalar uzerinde hesaplar; boylece buyuk
orneklemde (8505 vaka) tum karsilastirmalar eslesmis olur.

Kullanim:
  python ml/artifacts/f850/er_power.py --models A.onnx B.onnx \
      --selfplay sp.json --limit 8505 --seed 4242 --out er_power.json
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

ML_DIR = Path(__file__).resolve().parents[2]
if str(ML_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DIR))

import gnubg_er  # noqa: E402
from ensemble_er import _balanced_sample, _vectors  # noqa: E402

DEFAULT_GNUBG = Path(r"F:\Program Files (x86)\gnubg\gnubg-cli.exe")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--selfplay", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=8505)
    ap.add_argument("--seed", type=int, default=4242)
    ap.add_argument("--plies", type=int, default=2)
    ap.add_argument("--bearoff-share", type=float, default=0.0)
    ap.add_argument("--gnubg", type=Path, default=DEFAULT_GNUBG)
    ap.add_argument("--timeout", type=int, default=gnubg_er.DEFAULT_TIMEOUT)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    corpus = json.load(io.open(args.selfplay, encoding="utf-8"))
    sample = _balanced_sample(corpus["cases"], args.limit, args.seed, args.bearoff_share)
    usable, skipped = gnubg_er.split_cases(sample)
    print("ornek %d vaka (%d kullanilabilir)" % (len(sample), len(usable)), file=sys.stderr)

    scorers = [(Path(p).parent.name, gnubg_er.OnnxScorer(Path(p))) for p in args.models]
    names = [n for n, _ in scorers]

    session = gnubg_er.GnubgSession(
        args.gnubg, plies=args.plies, timeout=args.timeout, persistent=True
    )
    per_case: list[dict] = []
    try:
        for i, case in enumerate(usable, start=1):
            if i % 100 == 0:
                print("[%d/%d]" % (i, len(usable)), file=sys.stderr)
            after_states = case["afterStates"]
            tables = session.eval_afterstates(
                [a["board"] for a in after_states], -int(case["turn"])
            )
            eq = {
                p: [-gnubg_er._equity_at(t, p) for t in tables]
                for p in (0, 1, args.plies)
            }
            ref = eq[args.plies]
            best_index = max(range(len(ref)), key=lambda k: ref[k])
            best_equity = ref[best_index]

            def _loss(idx: int) -> float:
                return round(best_equity - ref[idx], 6)

            row = {
                "name": str(case.get("name", "?")),
                "phase": case.get("phase", "?"),
                "bestIndex": best_index,
                "choices": {},
            }
            for p in (0, 1):
                idx = max(range(len(eq[p])), key=lambda k: eq[p][k])
                row["choices"]["gnubg%d" % p] = {
                    "index": idx, "loss": _loss(idx), "exact": idx == best_index,
                }

            vectors = _vectors(case)
            logits = {n: s.logits(vectors) for n, s in scorers}
            for n in names:
                idx = max(range(len(logits[n])), key=lambda k: logits[n][k])
                row["choices"][n] = {
                    "index": idx, "loss": _loss(idx), "exact": idx == best_index,
                }

            mean_logits = [
                sum(logits[n][k] for n in names) / len(names)
                for k in range(len(after_states))
            ]
            eidx = max(range(len(mean_logits)), key=lambda k: mean_logits[k])
            row["choices"]["ensemble"] = {
                "index": eidx, "loss": _loss(eidx), "exact": eidx == best_index,
            }
            row["oracleLoss"] = round(
                min(row["choices"][n]["loss"] for n in names), 6
            )
            per_case.append(row)
    finally:
        session.close()

    keys = ["gnubg0", "gnubg1"] + names + ["ensemble"]

    def _summary(key: str) -> dict:
        losses = [c["choices"][key]["loss"] for c in per_case]
        exact = [c["choices"][key]["exact"] for c in per_case]
        n = len(losses)
        return {
            "count": n,
            "mean": round(sum(losses) / n, 6) if n else 0.0,
            "exactMatchRate": round(sum(1 for e in exact if e) / n, 4) if n else 0.0,
            "max": round(max(losses), 6) if n else 0.0,
        }

    out = {
        "selfplay": str(args.selfplay),
        "limit": args.limit,
        "seed": args.seed,
        "referencePlies": args.plies,
        "skipped": skipped,
        "keys": keys,
        "summary": {k: _summary(k) for k in keys},
        "oracle": {
            "mean": round(sum(c["oracleLoss"] for c in per_case) / len(per_case), 6),
        },
        "perCase": per_case,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    io.open(args.out, "w", encoding="utf-8", newline="\n").write(
        json.dumps(out, indent=1, ensure_ascii=True) + "\n"
    )

    print()
    for k in keys:
        s = out["summary"][k]
        print("%-12s ER = %.6f  tam isabet = %.4f" % (k, s["mean"], s["exactMatchRate"]))
    print("%-12s ER = %.6f" % ("oracle", out["oracle"]["mean"]))
    print("yazildi: %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())