"""F8-50.30: onbellekteki gnubg 2-ply referansina karsi **oyun yollarini** olcer.

``er_score.py`` yalnizca politika kafasini (``policy`` yolu) olcer. Arama
kaldiracini olcmek icin ``value`` ve ``search1`` yollari da gerekir; bu betik
``er_paths.choose_*`` secicilerini kullanir ve referansi onbellekten okur
(gnubg'ye hic dokunmaz).

Cikti semasi ``er_score.py`` ile aynidir: ``keys``, ``summary``, ``oracle``,
``perCase``. Bu yuzden ``er_power_report.py`` ve ``er_compare.py`` dogrudan
uygulanabilir.

Kullanim:
  python ml/artifacts/f850/er_score_path.py --cache er_ref_8505.json \
      --selfplay sp.json --model A.onnx --paths policy,value,search1 \
      --out er_paths_A.json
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

import er_paths  # noqa: E402
import gnubg_er  # noqa: E402
from ensemble_er import _balanced_sample  # noqa: E402


def _choose_topk(scorer, case: dict, k: int) -> int:
    """F8-50.30: politika ilk k adayi, deger kafasiyla yeniden sirala.

    Deger kafasi genel siralamada politika kafasindan kotu (ER 0,005090'a
    karsi 0,003044) ama politika yanildiginda daha iyi (76 buyuk hatada
    0,0539'a karsi 0,0900). Bu yol, deger kafasinin yalnizca politikanin
    yakin adaylari arasinda ince ayrim yapip yapamadigini olcer.
    """
    turn = int(case["turn"])
    states = [
        (a["board"], a["whiteOff"], a["blackOff"]) for a in case["afterStates"]
    ]
    vectors = er_paths._vectors_for(states, turn)
    logits = scorer.logits(vectors)
    order = sorted(range(len(logits)), key=lambda i: logits[i], reverse=True)
    short = order[: max(1, min(k, len(order)))]
    values = scorer.values(vectors)
    return max(short, key=lambda i: values[i])


def _choose(
    path: str, scorer, case: dict, calib=None, topk: int = 3, scorers=None
) -> tuple[int, int]:
    if path == "ensemble":
        # F8-50.31: esit gucte modellerin ortalama logit'i (bkz. er_paths).
        if not scorers:
            raise ValueError("ensemble yolu icin birden fazla --model gerekli")
        return er_paths.choose_ensemble(scorers, case), 0
    if path == "policy":
        return er_paths.choose_policy(scorer, case), 0
    if path == "value":
        return er_paths.choose_value(scorer, case), 0
    if path.startswith("topk"):
        k = int(path[4:]) if len(path) > 4 else topk
        return _choose_topk(scorer, case, k), 0
    if path == "search1":
        return er_paths.choose_search1(scorer, case)
    if path == "search1logit":
        # F8-50.30: yaprak degerleri politika kafasindan (``policy_logit``).
        return er_paths.choose_search1(scorer, case, value_fn=scorer.logits)
    if path == "search1cal":
        # F8-50.30: logit -> equity dogrusal kalibrasyonu (``--calib``).
        if calib is None:
            raise ValueError("search1cal icin --calib gerekli")
        scale, bias = calib

        def _fn(vectors):
            return [scale * v + bias for v in scorer.logits(vectors)]

        return er_paths.choose_search1(scorer, case, value_fn=_fn)
    raise ValueError("bilinmeyen yol: %r" % (path,))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--selfplay", type=Path, required=True)
    ap.add_argument(
        "--model",
        type=str,
        required=True,
        help="ONNX yolu; 'ensemble' yolu icin virgulle ayrilmis liste",
    )
    ap.add_argument("--paths", default="policy,value,search1")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument(
        "--only",
        type=Path,
        default=None,
        help="vaka adlarindan olusan JSON liste; verilirse yalnizca bunlar olculur",
    )
    ap.add_argument(
        "--calib",
        default=None,
        help="search1cal icin 'scale,bias' (logit -> equity dogrusal kalibrasyon)",
    )
    ap.add_argument(
        "--topk",
        type=int,
        default=3,
        help="'topk' yolu icin politika ilk k aday sayisi (yol adi 'topk5' ise 5)",
    )
    args = ap.parse_args()
    calib = None
    if args.calib:
        parts = [float(x) for x in args.calib.split(",")]
        if len(parts) != 2:
            print("hata: --calib 'scale,bias' biciminde olmali", file=sys.stderr)
            return 1
        calib = (parts[0], parts[1])

    paths = [p.strip() for p in args.paths.split(",") if p.strip()]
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

    pairs = list(zip(usable, cache["cases"]))
    if args.only is not None:
        wanted = set(json.load(io.open(args.only, encoding="utf-8")))
        pairs = [p for p in pairs if p[1]["name"] in wanted]
        if not pairs:
            print("hata: --only hicbir vakayla eslesmedi", file=sys.stderr)
            return 1

    model_paths = [Path(p.strip()) for p in args.model.split(",") if p.strip()]
    scorers = [gnubg_er.OnnxScorer(p) for p in model_paths]
    scorer = scorers[0]
    per_case: list[dict] = []
    for index, (case, cached) in enumerate(pairs, start=1):
        ref = cached["ref"]
        best_index = max(range(len(ref)), key=lambda k: ref[k])
        best_equity = ref[best_index]
        row = {
            "name": cached["name"],
            "phase": cached["phase"],
            "bestIndex": best_index,
            "choices": {},
        }
        for path in paths:
            chosen, _terminal = _choose(
                path, scorer, case, calib, args.topk, scorers
            )
            row["choices"][path] = {
                "index": int(chosen),
                "loss": round(best_equity - ref[chosen], 6),
                "exact": int(chosen) == best_index,
            }
        row["oracleLoss"] = round(
            min(row["choices"][p]["loss"] for p in paths), 6
        )
        per_case.append(row)
        if not args.quiet and index % 500 == 0:
            print("[%d/%d]" % (index, len(pairs)), file=sys.stderr, flush=True)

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
        "model": ",".join(str(p) for p in model_paths),
        "limit": cache["limit"],
        "seed": cache["seed"],
        "referencePlies": cache["referencePlies"],
        "skipped": cache["skipped"],
        "keys": paths,
        "summary": {k: _summary(k) for k in paths},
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
    for k in paths:
        s = out["summary"][k]
        print("%-12s ER = %.6f  tam isabet = %.4f" % (k, s["mean"], s["exactMatchRate"]))
    print("%-12s ER = %.6f" % ("oracle", out["oracle"]["mean"]))
    print("yazildi: %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())