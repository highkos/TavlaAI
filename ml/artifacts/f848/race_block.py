"""F8-48.3: race blogu -- butun self-disi race vakalari.

F8-48 gosterdi ki P4 race'te en kotu kol (v4 0.006078, v5 0.006852) ve bu
iki bagimsiz ornekte de ayni yonde. Ama n=115 ve GA'lar sifira dayaniyor.

Bu betik v3'un `cases` + `diagnostic` havuzundaki **butun** self-disi race
vakalarini (410) tek bir kumede toplar. Ayni havuz oldugu icin dagilim ayni
(84% tek-yanli), ama n 3.6x buyuk.
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
REF = os.path.join(ROOT, "ml", "artifacts", "reference_corpus_v3.json")
OUT = os.path.join(ROOT, "ml", "artifacts", "f848", "race_block.json")


def main():
    src = json.load(open(REF, encoding="utf-8"))
    pool = list(src["cases"]) + list(src["diagnostic"])
    seen = set()
    picked = []
    for c in pool:
        if str(c.get("phase")) != "race":
            continue
        if str(c.get("source")) == "self":
            continue
        if c["name"] in seen:
            continue
        seen.add(c["name"])
        picked.append(c)

    counts = {}
    for c in picked:
        counts[str(c.get("source"))] = counts.get(str(c.get("source")), 0) + 1

    payload = {
        "corpusVersion": 4,
        "generator": "ml/artifacts/f848/race_block.py",
        "derivedFrom": "ml/artifacts/reference_corpus_v3.json",
        "note": "Butun self-disi race vakalari (cases + diagnostic).",
        "phaseCounts": {"contact": 0, "race": len(picked), "bar": 0, "bearoff": 0, "closed": 0},
        "sourceCounts": counts,
        "cases": picked,
        "splits": {"all": [c["name"] for c in picked]},
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("yazildi %s: %d vaka, kaynaklar %s" % (OUT, len(picked), counts))


if __name__ == "__main__":
    main()