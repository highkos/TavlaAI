"""F8-47: referans korpusa bearoff blogu ekle.

Referans korpus v3'un `cases` bolumu (1000 vaka) contact/bar/race icerir,
bearoff **hic yok** -- gercek oyunda ise %17,1. Bu yuzden ER olcumunun
bearoff kapsamasi sifirdi.

v3'un `diagnostic` bolumunde 508 bearoff vakasi var. Bu betik onlari
ayri bir korpus dosyasina yazar; boylece v3'un headline sayilari
bozulmadan bearoff ER'si olculebilir.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "ml"))

REF = os.path.join(ROOT, "ml", "artifacts", "reference_corpus_v3.json")
OUT = os.path.join(ROOT, "ml", "artifacts", "f847", "bearoff_eval.json")


def main():
    src = json.load(open(REF, encoding="utf-8"))
    bearoff = [c for c in src["diagnostic"] if str(c.get("phase")) == "bearoff"]
    print("bearoff vakasi: %d" % len(bearoff))
    names = [c["name"] for c in bearoff]
    if len(set(names)) != len(names):
        raise SystemExit("tekrarlanan isim")

    payload = {
        "corpusVersion": 3,
        "generator": "ml/runs/f847/bearoff_eval.py",
        "derivedFrom": "ml/artifacts/reference_corpus_v3.json",
        "note": (
            "v3'un diagnostic bolumundeki bearoff vakalari. v3'un headline "
            "cases bolumunde bearoff yok; bu dosya o boslugu kapatir."
        ),
        "phaseCounts": {"bearoff": len(bearoff)},
        "sourceCounts": {},
        "cases": bearoff,
        "splits": {"all": names},
    }
    counts = {}
    for c in bearoff:
        s = str(c.get("source", "?"))
        counts[s] = counts.get(s, 0) + 1
    payload["sourceCounts"] = counts
    print("kaynaklar: %s" % counts)

    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("yazildi: %s" % OUT)


if __name__ == "__main__":
    main()