"""F8-37: gnubg ply merdiveni -- search1 gnubg 1-ply seviyesinde mi?

F8-36 (max yanliligi reddedildi, hedef uyusmazligi dogrulandi) su
aciklamayi birakti: bizim `search1`'imiz derinlik olarak gnubg **1-ply**'a
karsilik gelir, olcum ise gnubg **2-ply** referansina karsi yapiliyor.
Politika kafasi gnubg 2-ply'nin *secimini* dogrudan taklit ettigi icin
0-ply politika 1-ply aramayi geciyor.

Bu betik o aciklamayi dogrudan test eder: gnubg'nin **kendi** secimini
0/1/2-ply'da 2-ply referansina karsi olcer. gnubg 1-ply ER'si bizim
search1 ER'sine (~0,010-0,012) yakinsa aciklama dogrulanir.

gnubg'nin `eval` komutu en fazla 2-ply uretir (F6-32); 3-ply icin `hint`
protokolu gerekir. `gnubg2` bu yuzden referansin kendisidir ve ~0 ER
vermeli -- bu, kosumun tutarliligi icin bir kontrol noktasidir.

gnubg ply semantigi: bir afterstate'in N-ply degeri, N katmanlik
lookahead ile hesaplanir. 1-ply deger = `-E[max_o V_0(o)]` -- bizim
`search1`'in ta kendisi, ama gnubg'nin 0-ply neti ile.

Kullanim:
    python ml/runs/f837/ply_ladder.py --out ml/runs/f837/ladder.json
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

PLIES = (0, 1, 2)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=str(ROOT / "ml/artifacts/reference_corpus_v3.json"))
    ap.add_argument("--cache", default=str(ROOT / "ml/runs/f832/ref_v3_all.json"))
    ap.add_argument("--split", default="all")
    ap.add_argument("--gnubg", default=None)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--out", default=None)
    ap.add_argument("--samples", type=int, default=4000)
    args = ap.parse_args()

    corpus = json.load(open(args.corpus, encoding="utf-8"))
    cases = corpus2.select_cases(corpus, args.split)
    ref = value_diag.load_reference(Path(args.cache), cases)
    if ref is None:
        raise SystemExit("referans onbellegi uyusmuyor: %s" % args.cache)
    equities, best = ref

    exe = gnubg_er.find_gnubg(args.gnubg)
    if exe is None:
        raise SystemExit("gnubg bulunamadi")

    phases = [str(c.get("phase", "?")) for c in cases]
    losses = {}
    matches = {}
    for plies in PLIES:
        name = "gnubg%d" % plies
        losses[name] = []
        matches[name] = 0
        with gnubg_er.GnubgSession(exe, plies=plies, timeout=args.timeout,
                                   persistent=True) as session:
            for i, (case, eq, bi) in enumerate(zip(cases, equities, best), start=1):
                turn = int(case["turn"])
                tables = session.eval_afterstates(
                    [a["board"] for a in case["afterStates"]], -turn
                )
                vals = [-gnubg_er._equity_at(t, plies) for t in tables]
                idx = value_diag.argmax(vals)
                losses[name].append(eq[bi] - eq[idx])
                if idx == bi:
                    matches[name] += 1
                if i % 100 == 0:
                    print("[%s %d/%d]" % (name, i, len(cases)), file=sys.stderr)

    report = {"caseCount": len(cases), "plies": list(PLIES), "paths": {}}
    for name in losses:
        summary = er_paths._summarize_path(name, losses[name], phases, {}, 0)
        payload = summary.to_dict()
        payload["exactMatchRate"] = round(matches[name] / float(len(cases)), 6)
        report["paths"][name] = payload
        p = payload
        print("%-8s ER=%.6f [%.6f, %.6f] tam=%.3f bar=%.6f contact=%.6f race=%.6f"
              % (name, p["mean"], p["ciLow"], p["ciHigh"], p["exactMatchRate"],
                 p["phaseMeans"]["bar"], p["phaseMeans"]["contact"],
                 p["phaseMeans"]["race"]))
    report["perCase"] = {k: [round(v, 9) for v in losses[k]] for k in losses}
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)

    print()
    for name in losses:
        d = value_diag.paired_difference(losses[name], losses["gnubg0"],
                                         samples=args.samples)
        report.setdefault("paired", {})["%s_vs_gnubg0" % name] = d
        print("%-8s vs gnubg0 %+.6f [%+.6f, %+.6f] %s"
              % (name, d["mean"], d["ciLow"], d["ciHigh"], d["better"]))

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        json.dump(report, open(args.out, "w", encoding="utf-8"), indent=1)
        print("yazildi: %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
