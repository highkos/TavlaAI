"""F8-47: referans korpusun faz-bazli ER'si (value_diag perCase'ten).

value_diag_P4.json ``perCase["policy"]`` kaybi vaka sirasina gore tutar ve
vakalar ``case["phase"]`` tasir. Boylece faz-bazli ER ve SE dogrudan
hesaplanabilir -- phase_er.py'nin val.npz tarafiyla ayni olcum.
"""
import json
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "ml"))

import corpus2  # noqa: E402

REF = os.path.join(ROOT, "ml", "artifacts", "reference_corpus_v3.json")
DIAG = os.path.join(ROOT, "ml", "artifacts", "f844", "value_diag_P4.json")
OUT = os.path.join(ROOT, "ml", "runs", "f847", "ref_phase_er.json")

PHASES = ("contact", "bar", "bearoff", "race", "closed")


def main():
    corpus = json.load(open(REF, encoding="utf-8"))
    cases = corpus2.select_cases(corpus, "all")
    diag = json.load(open(DIAG, encoding="utf-8"))
    losses = diag["perCase"]["policy"]
    print("vaka %d, kayip %d" % (len(cases), len(losses)))
    if len(cases) != len(losses):
        raise SystemExit("sira uyusmuyor")

    phases = np.asarray([str(c.get("phase", "?")) for c in cases], dtype=object)
    er = np.asarray(losses, dtype=np.float64)
    rows = {}
    for ph in PHASES:
        m = phases == ph
        if not m.any():
            rows[ph] = {"n": 0, "share": 0.0, "er": None, "se": None}
            continue
        v = er[m]
        rows[ph] = {
            "n": int(m.sum()),
            "share": float(m.sum() / er.size),
            "er": float(v.mean()),
            "se": float(v.std(ddof=1) / np.sqrt(v.size)) if v.size > 1 else None,
        }
    print("referans ER = %.6f (n=%d)" % (er.mean(), er.size))
    for ph in PHASES:
        r = rows[ph]
        print("  %-8s n=%4d share=%.3f ER=%s SE=%s" % (
            ph, r["n"], r["share"],
            "%.6f" % r["er"] if r["er"] is not None else "-",
            "%.6f" % r["se"] if r["se"] is not None else "-"))

    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"er": float(er.mean()), "n": int(er.size), "byPhase": rows},
                  fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("yazildi: %s" % OUT)


if __name__ == "__main__":
    main()