"""F8-50.23: onbellekteki referansa karsi secim kriterini olcer.

``er_score.py`` yalnizca politika basi argmax'ini kullanir. Modelin bir de
deger basi var (``--value-target cand``); ``gnubg_er.score_afterstates``
``value`` kriterini zaten destekliyor. Bu betik ayni onbellek uzerinde
politika / deger / ortalama-logit kriterlerini yan yana olcer.

Kullanim:
  python ml/artifacts/f850/er_criterion.py --cache er_ref_8505.json \
      --selfplay sp.json --models A.onnx B.onnx --out er_criterion.json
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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--selfplay", type=Path, required=True)
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    cache = json.load(io.open(args.cache, encoding="utf-8"))
    corpus = json.load(io.open(args.selfplay, encoding="utf-8"))
    sample = _balanced_sample(corpus["cases"], cache["limit"], cache["seed"], 0.0)
    usable, _skipped = gnubg_er.split_cases(sample)
    if len(usable) != len(cache["cases"]):
        print(
            "hata: vaka sayisi uyusmuyor (%d != %d)"
            % (len(usable), len(cache["cases"])),
            file=sys.stderr,
        )
        return 1

    scorers = [(Path(p).parent.name, gnubg_er.OnnxScorer(Path(p))) for p in args.models]
    names = [n for n, _ in scorers]

    per_case: list[dict] = []
    for case, cached in zip(usable, cache["cases"]):
        ref = cached["ref"]
        best_index = max(range(len(ref)), key=lambda k: ref[k])
        best_equity = ref[best_index]

        def _loss(idx: int) -> float:
            return round(best_equity - ref[idx], 6)

        vectors = _vectors(case)
        pol = {n: s.logits(vectors) for n, s in scorers}
        val = {n: s.values(vectors) for n, s in scorers}

        def _argmax(scores: list[float]) -> int:
            return max(range(len(scores)), key=lambda k: scores[k])

        def _mean(d: dict[str, list[float]]) -> list[float]:
            return [
                sum(d[n][k] for n in names) / len(names) for k in range(len(ref))
            ]

        row = {
            "name": cached["name"],
            "phase": cached["phase"],
            "bestIndex": best_index,
            "choices": {},
        }
        for n in names:
            for crit, table in (("policy", pol), ("value", val)):
                idx = _argmax(table[n])
                row["choices"]["%s:%s" % (n, crit)] = {
                    "index": idx, "loss": _loss(idx), "exact": idx == best_index,
                }
        for crit, table in (("policy", pol), ("value", val)):
            idx = _argmax(_mean(table))
            row["choices"]["ensemble:%s" % crit] = {
                "index": idx, "loss": _loss(idx), "exact": idx == best_index,
            }

        per_case.append(row)

    keys = list(per_case[0]["choices"].keys())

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
        "limit": cache["limit"],
        "seed": cache["seed"],
        "referencePlies": cache["referencePlies"],
        "skipped": cache["skipped"],
        "keys": keys,
        "summary": {k: _summary(k) for k in keys},
        "perCase": per_case,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    io.open(args.out, "w", encoding="utf-8", newline="\n").write(
        json.dumps(out, indent=1, ensure_ascii=True) + "\n"
    )

    print()
    for k in keys:
        s = out["summary"][k]
        print("%-22s ER = %.6f  tam isabet = %.4f" % (k, s["mean"], s["exactMatchRate"]))
    print("yazildi: %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())