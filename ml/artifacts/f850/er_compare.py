"""F8-50.27: iki ``er_score`` dosyasini ayni vakalar uzerinde esli karsilastirir.

``er_power_report.py`` tek dosyanin icindeki anahtarlari karsilastirir; iki
ayri kosunun modelleri (ornek: P11 ve P10) ayni dosyada bulunmadigi icin
bu betik gerekir. Vakalar ``name`` alanina gore hizalanir; iki dosyanin
vaka kumesi ayni olmak zorundadir.

Kullanim:
  python ml/artifacts/f850/er_compare.py er_score_P11.json P11_gammon \
      er_score_P10.json P10_gammon --out er_compare_P11_P10.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from er_power_report import paired  # noqa: E402


def _losses(path: Path, key: str) -> dict[str, float]:
    d = json.load(open(path, encoding="utf-8"))
    if key not in d["summary"]:
        raise SystemExit("hata: %s icinde '%s' yok (mevcut: %s)" % (path, key, ", ".join(d["keys"])))
    return {c["name"]: float(c["choices"][key]["loss"]) for c in d["perCase"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("a_path", type=Path)
    ap.add_argument("a_key")
    ap.add_argument("b_path", type=Path)
    ap.add_argument("b_key")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)

    a = _losses(args.a_path, args.a_key)
    b = _losses(args.b_path, args.b_key)
    if set(a) != set(b):
        raise SystemExit(
            "hata: vaka kumeleri farkli (%d vs %d)" % (len(a), len(b))
        )
    names = sorted(a)
    da = [a[n] for n in names]
    db = [b[n] for n in names]
    r = paired(da, db)

    print("vaka sayisi: %d" % len(names))
    print("%-12s ER = %.6f" % (args.a_key, sum(da) / len(da)))
    print("%-12s ER = %.6f" % (args.b_key, sum(db) / len(db)))
    print()
    print(
        "%s - %s = %+.6f  [%+.6f, %+.6f]  anlamli: %s"
        % (
            args.a_key,
            args.b_key,
            r["mean"],
            r["ciLow"],
            r["ciHigh"],
            "EVET" if r["significant"] else "hayir",
        )
    )
    print(
        "A daha iyi: %d, B daha iyi: %d, esit: %d"
        % (r["aBetter"], r["bBetter"], r["tie"])
    )

    if args.out:
        payload = {
            "a": {"path": str(args.a_path), "key": args.a_key, "mean": sum(da) / len(da)},
            "b": {"path": str(args.b_path), "key": args.b_key, "mean": sum(db) / len(db)},
            **r,
        }
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, indent=2, sort_keys=True)
            fh.write("\n")
        print("yazildi: %s" % args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())