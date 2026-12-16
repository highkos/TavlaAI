"""F8-50.18 -- statik degerlendirme tavani: gnubg 0-ply / 1-ply ER'si.

Neden. Bes kaldirac ER'yi ~0,0040'da birakti ve topluluk 0,003688 verdi
(anlamli degil). Model 221 boyutlu **statik** bir degerlendiricidir: bir
afterstate gorur ve 2-ply aramanin en iyi hamlesini tahmin eder. Bu bir
tahmin problemidir, arama degil.

Olculmesi gereken sey: gnubg'nin **kendi** statik degerlendirmesi (0-ply)
2-ply referansina karsi ne kadar ER yapiyor? Eger 0-ply ER'si ~0,004 ise
model statik degerlendirme tavanina dayanmistir ve kalan tek kaldirac
**arama**dir (cikarimda 2-ply ileri bakis), egitim degil.

Ayni 1000 vaka, ayni gnubg degerlendirmeleri (eslesmis). ``eval`` tablosu
``static``/``1``/``2`` sutunlarini birlikte dondurur, yani tek gecişte
0-ply, 1-ply ve 2-ply secimleri hesaplanir.

Kullanim:
  python ml/artifacts/f850/ply_ceiling.py --selfplay sp.json \
      --limit 1000 --seed 4242 --out ply_ceiling.json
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
from ensemble_er import _balanced_sample  # noqa: E402

DEFAULT_GNUBG = Path(r"F:\Program Files (x86)\gnubg\gnubg-cli.exe")


def main() -> int:
    ap = argparse.ArgumentParser()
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

    session = gnubg_er.GnubgSession(
        args.gnubg, plies=args.plies, timeout=args.timeout, persistent=True
    )
    per_case: list[dict] = []
    try:
        for i, case in enumerate(usable, start=1):
            if i % 50 == 0:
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

            row = {
                "name": str(case.get("name", "?")),
                "phase": case.get("phase", "?"),
                "bestIndex": best_index,
                "bestEquity": round(best_equity, 6),
                "choices": {},
            }
            for p in (0, 1, args.plies):
                idx = max(range(len(eq[p])), key=lambda k: eq[p][k])
                row["choices"][str(p)] = {
                    "index": idx,
                    "loss": round(best_equity - ref[idx], 6),
                    "exact": idx == best_index,
                }
            per_case.append(row)
    finally:
        session.close()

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
        "summary": {str(p): _summary(str(p)) for p in (0, 1, args.plies)},
        "perCase": per_case,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    io.open(args.out, "w", encoding="utf-8", newline="\n").write(
        json.dumps(out, indent=1, ensure_ascii=True) + "\n"
    )

    print()
    for p in (0, 1, args.plies):
        s = out["summary"][str(p)]
        print("gnubg %d-ply  ER = %.6f  tam isabet = %.4f" % (
            p, s["mean"], s["exactMatchRate"]))
    print("yazildi: %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())