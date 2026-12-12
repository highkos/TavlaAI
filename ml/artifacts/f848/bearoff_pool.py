"""F8-48.6: bearoff havuzunu genislet -- selfplay bearoff vakalarini ekle.

F8-48.4 gosterdi ki temsili kumenin tavani bearoff havuzuna bagli (281
self-disi vaka, N=1643). `ml/runs/f840/selfplay_eval.json` 344 bearoff
vakasi daha iceriyor (N'nin kendi oyunlarindan).

Dagilimlar yakin ama ayni degil:
  gercek   n=508  pip farki medyan -22  ceyrekler [-68.8, +7.0]  off medyan 3
  selfplay n=344  pip farki medyan -13  ceyrekler [-53.8, +13.0] off medyan 5

Yani selfplay biraz daha *gec* bearoff. Bu yuzden blok tek havuz olarak
kullanilmadan once kaynak bazinda ayri raporlanmali.

Kullanim:
    python ml/artifacts/f848/bearoff_pool.py
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
REAL = os.path.join(ROOT, "ml", "artifacts", "f847", "bearoff_eval.json")
SP = os.path.join(ROOT, "ml", "runs", "f840", "selfplay_eval.json")
OUT = os.path.join(HERE, "bearoff_pool.json")


def main():
    real = json.load(open(REAL, encoding="utf-8"))["cases"]
    sp = json.load(open(SP, encoding="utf-8"))
    spc = sp["cases"] if isinstance(sp, dict) else sp
    spb = [c for c in spc if str(c.get("phase")) == "bearoff"]

    seen = set()
    picked = []
    for c in real:
        if c["name"] in seen:
            continue
        seen.add(c["name"])
        picked.append(dict(c, pool="real"))
    added = 0
    for c in spb:
        if c["name"] in seen:
            continue
        seen.add(c["name"])
        picked.append(dict(c, pool="selfplay"))
        added += 1

    counts = {}
    for c in picked:
        counts[c["pool"]] = counts.get(c["pool"], 0) + 1

    payload = {
        "corpusVersion": 4,
        "generator": "ml/artifacts/f848/bearoff_pool.py",
        "derivedFrom": ["ml/artifacts/f847/bearoff_eval.json",
                        "ml/runs/f840/selfplay_eval.json"],
        "note": "Gercek + selfplay bearoff havuzu; `pool` alani kaynagi ayirir.",
        "phaseCounts": {"contact": 0, "race": 0, "bar": 0,
                        "bearoff": len(picked), "closed": 0},
        "poolCounts": counts,
        "cases": picked,
        "splits": {"all": [c["name"] for c in picked]},
    }
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print("yazildi %s: %d vaka (%s), %d yeni" % (OUT, len(picked), counts, added))


if __name__ == "__main__":
    main()