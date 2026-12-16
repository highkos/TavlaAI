"""F8-50.17 -- ``ensemble_er.py`` ciktisindan ``paired_er.py`` girdisi uretir.

``ensemble_er.py`` tek gezinmede tum modelleri + toplulugu olcer ve
``perCase`` icinde ``models``/``ensemble`` sozlukleri tutar. ``paired_er.py``
ise ``selfplay_shift.py er`` bicimini (``perCase[].loss``) bekler. Bu betik
o iki bicim arasinda kopyalar; boylece eslesmis bootstrap ayni vakalar
uzerinde calisir.

Kullanim:
  python ml/artifacts/f850/ensemble_to_er.py ensemble.json --key ensemble --out er_ens.json
  python ml/artifacts/f850/ensemble_to_er.py ensemble.json --key P8_gammon --out er_p8.json
"""

from __future__ import annotations

import argparse
import io
import json
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", type=Path)
    ap.add_argument("--key", required=True, help="'ensemble' veya model adi")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    d = json.load(io.open(args.source, encoding="utf-8"))
    key = args.key
    if key == "ensemble":
        losses = [c["ensemble"]["loss"] for c in d["perCase"]]
        exact = [c["ensemble"]["exact"] for c in d["perCase"]]
        summary = d["ensemble"]
    else:
        if key not in d["models"]:
            raise SystemExit("bilinmeyen anahtar: %s (var: %s)" % (key, d["models"]))
        losses = [c["models"][key]["loss"] for c in d["perCase"]]
        exact = [c["models"][key]["exact"] for c in d["perCase"]]
        summary = d["summary"][key]

    per_case = [
        {
            "name": c["name"],
            "phase": c["phase"],
            "loss": loss,
            "exact": ex,
        }
        for c, loss, ex in zip(d["perCase"], losses, exact)
    ]
    out = {
        "caseCount": len(per_case),
        "plies": d["plies"],
        "summary": summary,
        "perCase": per_case,
        "model": key,
        "selfplay": d["selfplay"],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    io.open(args.out, "w", encoding="utf-8", newline="\n").write(
        json.dumps(out, indent=1, ensure_ascii=True) + "\n"
    )
    print("yazildi: %s  (%s, ER = %.6f)" % (args.out, key, summary["mean"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
