"""F8-38: deger kafasinin equity buyuklugune gore teshisi.

Kullanim:
    python ml/runs/f838/analyze.py --model L=ml/runs/f835/L_hv_cand_lw05/value_diag.json ...

Cikti: her model icin kova bazinda ER, mars kovasinda Spearman, faz bazinda ER.
"""
from __future__ import annotations

import argparse
import io
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml"))

import corpus2  # noqa: E402
import gnubg_er  # noqa: E402

CORPUS = ROOT / "ml" / "artifacts" / "reference_corpus_v3.json"
REF = ROOT / "ml" / "runs" / "f832" / "ref_v3_all.json"

BUCKETS = (
    ("|eq|<1", lambda a: a < 1.0),
    ("1<=|eq|<2", lambda a: 1.0 <= a < 2.0),
    ("2<=|eq|<3", lambda a: 2.0 <= a < 3.0),
    ("|eq|>=3", lambda a: a >= 3.0),
)


def spearman(a, b):
    n = len(a)
    if n < 3:
        return None
    ra = {v: i for i, v in enumerate(sorted(a))}
    rb = {v: i for i, v in enumerate(sorted(b))}
    xa = [ra[v] for v in a]
    xb = [rb[v] for v in b]
    ma = statistics.fmean(xa)
    mb = statistics.fmean(xb)
    num = sum((x - ma) * (y - mb) for x, y in zip(xa, xb))
    da = sum((x - ma) ** 2 for x in xa) ** 0.5
    db = sum((y - mb) ** 2 for y in xb) ** 0.5
    return num / (da * db) if da and db else None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", action="append", required=True,
                    help="ETIKET=value_diag.json")
    ap.add_argument("--onnx", action="append", default=[],
                    help="ETIKET=model.onnx (Spearman icin)")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)

    corpus = json.load(io.open(CORPUS, encoding="utf-8"))
    cases = corpus2.select_cases(corpus, "all")
    ref = json.load(io.open(REF, encoding="utf-8"))
    eqs = ref["equities"]
    best = ref["best"]
    onnx = dict(x.split("=", 1) for x in args.onnx)

    lines = []
    for spec in args.model:
        tag, path = spec.split("=", 1)
        d = json.load(io.open(path, encoding="utf-8"))
        lines.append("### %s" % tag)
        lines.append("")
        lines.append("| kova | n | politika ER | deger ER | blend ER | deger payi |")
        lines.append("|---|---|---|---|---|---|")
        for name, pred in BUCKETS:
            idx = [i for i in range(len(cases)) if pred(abs(eqs[i][best[i]]))]
            if not idx:
                continue
            pol = statistics.fmean(d["perCase"]["policy"][i] for i in idx)
            val = statistics.fmean(d["perCase"]["value"][i] for i in idx)
            bl = statistics.fmean(d["perCase"]["blend"][i] for i in idx)
            total = sum(d["perCase"]["value"])
            share = 100 * sum(d["perCase"]["value"][i] for i in idx) / total
            lines.append("| `%s` | %d | %.6f | %.6f | %.6f | %.1f%% |"
                         % (name, len(idx), pol, val, bl, share))
        lines.append("")
        for ph in ("bar", "contact", "race"):
            idx = [i for i, c in enumerate(cases) if c["phase"] == ph]
            pol = statistics.fmean(d["perCase"]["policy"][i] for i in idx)
            val = statistics.fmean(d["perCase"]["value"][i] for i in idx)
            bl = statistics.fmean(d["perCase"]["blend"][i] for i in idx)
            lines.append("* `%s` n=%d: politika %.6f / deger %.6f / blend %.6f"
                         % (ph, len(idx), pol, val, bl))
        lines.append("")
        if tag in onnx:
            scorer = gnubg_er.OnnxScorer(onnx[tag])
            for name, pred in BUCKETS:
                idx = [i for i in range(len(cases)) if pred(abs(eqs[i][best[i]]))]
                rhos = []
                for i in idx:
                    c = cases[i]
                    turn = int(c["turn"])
                    states = [(a["board"], a["whiteOff"], a["blackOff"])
                              for a in c["afterStates"]]
                    vecs = [gnubg_er.vectorize(b, w, k, perspective=turn)
                            for (b, w, k) in states]
                    r = spearman(eqs[i], scorer.values(vecs))
                    if r is not None:
                        rhos.append(r)
                if rhos:
                    lines.append("* `%s` Spearman: ortalama %.4f, medyan %.4f, rho<0.5 %d/%d"
                                 % (name, statistics.fmean(rhos),
                                    statistics.median(rhos),
                                    sum(1 for r in rhos if r < 0.5), len(rhos)))
            lines.append("")

    text = "\n".join(lines)
    print(text)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
