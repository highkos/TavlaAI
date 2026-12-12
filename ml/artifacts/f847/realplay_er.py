"""F8-47: gercek oyun faz paylariyla agirliklandirilmis ER.

Uc olcum birlestirilir:
  contact/bar/race -> referans korpus v3 (ml/artifacts/f847/ref_phase_er.json)
  bearoff          -> ml/artifacts/f847/bearoff_eval.json (508 vaka)

Agirliklar F8-44'un kontrol ornegindeki gercek oyun paylaridir.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
A = os.path.join(ROOT, "ml", "artifacts", "f847")
OUT = os.path.join(A, "realplay_er.json")

REAL_SHARES = {"contact": 0.433, "bar": 0.323, "race": 0.072, "bearoff": 0.171}


def main():
    ref = json.load(open(os.path.join(A, "ref_phase_er.json"), encoding="utf-8"))
    val = json.load(open(os.path.join(A, "phase_er.json"), encoding="utf-8"))
    bear = json.load(open(os.path.join(ROOT, "ml", "runs", "f847",
                                       "value_diag_P4_bearoff.json"), encoding="utf-8"))

    ref_er = {ph: r["er"] for ph, r in ref["byPhase"].items() if r["er"] is not None}
    ref_er["bearoff"] = float(bear["paths"]["policy"]["mean"])
    val_er = {ph: r["er"] for ph, r in val["byPhase"].items() if r["er"] is not None}

    def weighted(table):
        num = sum(REAL_SHARES[ph] * table[ph] for ph in REAL_SHARES if ph in table)
        den = sum(REAL_SHARES[ph] for ph in REAL_SHARES if ph in table)
        return num / den

    ref_w = weighted(ref_er)
    val_w = weighted(val_er)
    print("gercek oyun paylari: %s" % REAL_SHARES)
    print("referans + bearoff, agirlikli ER = %.6f" % ref_w)
    print("val.npz, agirlikli ER             = %.6f" % val_w)
    print("oran                              = %.2fx" % (ref_w / val_w))
    print("")
    print("ham (agirliksiz) referans ER      = %.6f" % ref["er"])
    print("ham (agirliksiz) val.npz ER       = %.6f" % val["valEr"])

    payload = {
        "realPlayShares": REAL_SHARES,
        "referenceWeightedEr": ref_w,
        "valWeightedEr": val_w,
        "ratio": ref_w / val_w,
        "referenceRawEr": ref["er"],
        "valRawEr": val["valEr"],
        "perPhase": {"reference": ref_er, "val": val_er},
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("yazildi: %s" % OUT)


if __name__ == "__main__":
    main()