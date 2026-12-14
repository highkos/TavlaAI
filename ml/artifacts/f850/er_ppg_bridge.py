"""F8-50.7: ER ile ppg arasindaki muhasebe koprusu.

Soru: 0,13 ppg'lik fark ayri bir mekanizma mi, yoksa hamle basina ER'in
kendisi mi?

Cevap: hamle basina ER'in kendisi. Bir oyunda oyuncu basina ~28 karar
noktasi var (``meanPlies`` 56,3 / 2). ER bu kararlarin ortalamasi oldugu
icin beklenen ppg kaybi kabaca ``ER * karar/oyun`` olmali. Olculen ppg
bununla %10 icinde ortusuyor; yani ppg farkini aciklamak icin ek bir
mekanizmaya gerek yok. Farki kapatmak icin ER'i dusurmek gerekir.

Kullanim:
    python er_ppg_bridge.py --er er_P5_1000.json --ppg ppg_P5_2ply.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--er", type=Path, required=True, help="selfplay_shift.py er ciktisi")
    ap.add_argument("--ppg", type=Path, required=True, help="vs_gnubg.py ciktisi")
    ap.add_argument("--label", default="")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    er = _load(args.er)
    ppg = _load(args.ppg)

    er_mean = float(er["summary"]["mean"])
    mean_plies = float(ppg["meanPlies"])
    decisions = mean_plies / 2.0
    predicted = er_mean * decisions
    observed = abs(float(ppg["ppg"]))
    ratio = observed / predicted if predicted else float("nan")

    row = {
        "label": args.label or Path(args.er).stem,
        "erMean": round(er_mean, 6),
        "meanPlies": round(mean_plies, 3),
        "decisionsPerPlayer": round(decisions, 3),
        "predictedPpgLoss": round(predicted, 5),
        "observedPpgLoss": round(observed, 5),
        "ratio": round(ratio, 4),
        "residualPpg": round(observed - predicted, 5),
        "erCases": int(er["caseCount"]),
        "ppgGames": int(ppg["games"]),
        "gnubgPlies": int(ppg["gnubgPlies"]),
    }
    print(json.dumps(row, indent=2, sort_keys=True))
    if args.out:
        args.out.write_text(json.dumps(row, indent=2, sort_keys=True) + "\n",
                            encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())