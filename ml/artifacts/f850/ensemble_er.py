"""F8-50.17 -- topluluk (ensemble) ER olcumu.

Bes bagimsiz kaldirac ER'yi ~0,0040'da birakti (F8-50.7/13/14/8). Ama
modellerin hatalari **bagimsiz**: ayni 1000 vakada 5 modelin hata kumeleri
kesisiyor ama ayni degil, ve "vaka basina en iyi model" oracle ER'si
0,001815 -- 0,0040'in yarisi. Bu, tek modelde kullanilmayan bir tavan
demek.

Bu betik o tavanin **gercek** karsiligini olcer: her aday icin
``policy_logit``'leri modeller arasinda ortalanir, argmax alinir. Oracle
degil, uygulanabilir bir kural.

Ayni gezinmede her modelin kendi ER'si ve oracle ER'si de hesaplanir, boylece
karsilastirma eslesmis olur (ayni gnubg degerlendirmeleri, ayni vakalar).

Kullanim:
  python ml/artifacts/f850/ensemble_er.py \
      --models A.onnx B.onnx C.onnx --selfplay sp.json \
      --limit 1000 --seed 4242 --out ensemble.json
"""

from __future__ import annotations

import argparse
import io
import json
import random
import sys
from pathlib import Path

ML_DIR = Path(__file__).resolve().parents[2]
if str(ML_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DIR))

import gnubg_er  # noqa: E402

DEFAULT_GNUBG = Path(r"F:\Program Files (x86)\gnubg\gnubg-cli.exe")
PHASE_TARGET = {"contact": 0.60, "bar": 0.25, "race": 0.15}


def _balanced_sample(cases, limit: int, seed: int, bearoff_share: float = 0.0):
    """``selfplay_shift.py``'deki orneklemenin ayni kopyasi (eslesmis vaka kumesi)."""
    rng = random.Random(seed)
    by_phase: dict[str, list] = {}
    for c in cases:
        by_phase.setdefault(c["phase"], []).append(c)
    picked = []
    bearoff_want = int(round(limit * bearoff_share)) if bearoff_share > 0 else 0
    main_limit = limit - bearoff_want
    for phase, share in PHASE_TARGET.items():
        pool = by_phase.get(phase, [])
        want = int(round(main_limit * share))
        if len(pool) <= want:
            picked.extend(pool)
        else:
            picked.extend(rng.sample(pool, want))
    if bearoff_want:
        pool = by_phase.get("bearoff", [])
        if len(pool) <= bearoff_want:
            picked.extend(pool)
        else:
            picked.extend(rng.sample(pool, bearoff_want))
    rng.shuffle(picked)
    return picked


def _vectors(case) -> list[list[float]]:
    turn = int(case["turn"])
    return [
        gnubg_er.vectorize(
            a["board"],
            int(a.get("whiteOff", 0)),
            int(a.get("blackOff", 0)),
            perspective=turn,
        )
        for a in case["afterStates"]
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--selfplay", type=Path, required=True)
    ap.add_argument("--limit", type=int, default=1000)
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
            if i % 50 == 0:
                print("[%d/%d]" % (i, len(usable)), file=sys.stderr)
            after_states = case["afterStates"]
            tables = session.eval_afterstates([a["board"] for a in after_states], -int(case["turn"]))
            equities = [-gnubg_er._equity_at(t, args.plies) for t in tables]
            best_index = max(range(len(equities)), key=lambda k: equities[k])
            best_equity = equities[best_index]

            vectors = _vectors(case)
            logits = {n: s.logits(vectors) for n, s in scorers}

            def _loss(idx: int) -> float:
                return best_equity - equities[idx]

            row = {
                "name": str(case.get("name", "?")),
                "phase": case.get("phase", "?"),
                "bestIndex": best_index,
                "bestEquity": round(best_equity, 6),
                "models": {},
            }
            for n in names:
                idx = max(range(len(logits[n])), key=lambda k: logits[n][k])
                row["models"][n] = {
                    "index": idx,
                    "loss": round(_loss(idx), 6),
                    "exact": idx == best_index,
                }

            # Topluluk: logit'lerin ortalamasi (tekduze softmax, argmax ayni).
            mean_logits = [
                sum(logits[n][k] for n in names) / len(names)
                for k in range(len(after_states))
            ]
            eidx = max(range(len(mean_logits)), key=lambda k: mean_logits[k])
            row["ensemble"] = {
                "index": eidx,
                "loss": round(_loss(eidx), 6),
                "exact": eidx == best_index,
            }
            # Oracle: vaka basina en iyi model (uygulanamaz ust sinir).
            row["oracleLoss"] = round(min(row["models"][n]["loss"] for n in names), 6)
            per_case.append(row)
    finally:
        session.close()

    def _summary(losses: list[float], exact: list[bool]) -> dict:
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
        "plies": args.plies,
        "skipped": skipped,
        "models": names,
        "summary": {
            n: _summary(
                [c["models"][n]["loss"] for c in per_case],
                [c["models"][n]["exact"] for c in per_case],
            )
            for n in names
        },
        "ensemble": _summary(
            [c["ensemble"]["loss"] for c in per_case],
            [c["ensemble"]["exact"] for c in per_case],
        ),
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
    for n in names:
        s = out["summary"][n]
        print("%-10s ER = %.6f  tam isabet = %.4f" % (n, s["mean"], s["exactMatchRate"]))
    print("%-10s ER = %.6f  tam isabet = %.4f" % (
        "TOPLULUK", out["ensemble"]["mean"], out["ensemble"]["exactMatchRate"]))
    print("%-10s ER = %.6f  (uygulanamaz ust sinir)" % ("oracle", out["oracle"]["mean"]))
    print("yazildi: %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
