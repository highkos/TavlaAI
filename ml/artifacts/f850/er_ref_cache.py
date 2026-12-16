"""F8-50.21: gnubg 2-ply referans equity vektorlerini onbellege alir.

``er_power.py`` her kosuda 6811 vaka icin gnubg 2-ply referansini yeniden
hesaplar (~2 saat); modeller ise saniyeler surer. Bu betik referansi bir kez
hesaplayip saklar, ``er_score.py`` sonra herhangi bir modeli ayni vakalar
uzerinde saniyeler icinde olcer.

Kullanim:
  python ml/artifacts/f850/er_ref_cache.py --selfplay sp.json --limit 8505 \
      --seed 4242 --plies 2 --out er_ref_8505.json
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

    session = gnubg_er.GnubgSession(
        args.gnubg, plies=args.plies, timeout=args.timeout, persistent=True
    )
    cases: list[dict] = []
    try:
        for i, case in enumerate(usable, start=1):
            if i % 100 == 0:
                print("[%d/%d]" % (i, len(usable)), file=sys.stderr)
            after_states = case["afterStates"]
            tables = session.eval_afterstates(
                [a["board"] for a in after_states], -int(case["turn"])
            )
            ref = [round(-gnubg_er._equity_at(t, args.plies), 6) for t in tables]
            cases.append(
                {
                    "name": str(case.get("name", "?")),
                    "phase": case.get("phase", "?"),
                    "ref": ref,
                }
            )
    finally:
        session.close()

    out = {
        "selfplay": str(args.selfplay),
        "limit": args.limit,
        "seed": args.seed,
        "referencePlies": args.plies,
        "skipped": skipped,
        "caseCount": len(cases),
        "cases": cases,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    io.open(args.out, "w", encoding="utf-8", newline="\n").write(
        json.dumps(out, indent=1, ensure_ascii=True) + "\n"
    )
    print("yazildi: %s (%d vaka)" % (args.out, len(cases)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())