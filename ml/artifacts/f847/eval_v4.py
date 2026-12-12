"""F8-47: temsili degerlendirme kumesi (v4).

F8-47.1/47.3 gosterdi ki:
  - korpusun kendi dogrulama bolmesi gercek ER'yi 1.77x kucuk gosteriyor,
  - referans korpus v3'un faz karisimi temsili degil (%60 contact, bearoff yok).

Bu betik v3'un `cases` + `diagnostic` havuzundan **gercek oyun faz paylariyla**
ornekler. `self` kaynagi dislanir: onlar modelin kendi oyunu, yani DAgger
yanliliginin ta kendisi.

Hedef n = 1600; bearoff havuzu (281) baglayici oldugu icin daha buyugu
mumkun degil.
"""
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "ml"))

REF = os.path.join(ROOT, "ml", "artifacts", "reference_corpus_v3.json")
OUT = os.path.join(ROOT, "ml", "artifacts", "f847", "eval_v4.json")

REAL_SHARES = {"contact": 0.433, "bar": 0.323, "race": 0.072, "bearoff": 0.171}
TARGET = 1600
SEED = 20261212
KEEP_SOURCES = ("gnubg2", "random")


def main():
    src = json.load(open(REF, encoding="utf-8"))
    pool = list(src["cases"]) + list(src["diagnostic"])
    by_phase = {}
    for c in pool:
        if str(c.get("source")) not in KEEP_SOURCES:
            continue
        by_phase.setdefault(str(c.get("phase")), []).append(c)

    rng = random.Random(SEED)
    picked = []
    plan = {}
    for ph, share in REAL_SHARES.items():
        want = int(round(share * TARGET))
        have = by_phase.get(ph, [])
        if want > len(have):
            raise SystemExit("%s: istenen %d, havuz %d" % (ph, want, len(have)))
        chosen = rng.sample(have, want)
        picked.extend(chosen)
        plan[ph] = {"want": want, "pool": len(have)}
        print("%-8s istenen %4d havuz %5d" % (ph, want, len(have)))

    names = [c["name"] for c in picked]
    if len(set(names)) != len(names):
        raise SystemExit("tekrarlanan isim")

    counts = {}
    sources = {}
    for c in picked:
        ph = str(c.get("phase"))
        counts[ph] = counts.get(ph, 0) + 1
        s = str(c.get("source"))
        sources[s] = sources.get(s, 0) + 1

    payload = {
        "corpusVersion": 4,
        "generator": "ml/runs/f847/eval_v4.py",
        "derivedFrom": "ml/artifacts/reference_corpus_v3.json",
        "seed": SEED,
        "targetPositions": TARGET,
        "realPlayShares": REAL_SHARES,
        "excludedSources": ["self"],
        "note": (
            "Gercek oyun faz paylariyla orneklenmis temsili degerlendirme "
            "kumesi. v3'un headline bolumu teshis icin tasarlandi (%60 "
            "contact); bu kume temsil icin."
        ),
        "phaseCounts": counts,
        "sourceCounts": sources,
        "cases": picked,
        "splits": {"all": names},
    }
    print("toplam %d, fazlar %s, kaynaklar %s" % (len(picked), counts, sources))

    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("yazildi: %s" % OUT)


if __name__ == "__main__":
    main()