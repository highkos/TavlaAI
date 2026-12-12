"""F8-48.3: race blogu analizi.

`race_block.json` (560 self-disi race vakasi) uzerinde bes kolun olcumunu
okur, esli karsilastirir ve `race_block.json`'u ureten dagilimi raporlar.

Kullanim:
    python ml/artifacts/f848/race_analyze.py
"""
import json
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
ARMS = ["N", "P2", "P3c", "P3d", "P4"]
RESAMPLES = 20000
SEED = 20261214


def paired(da, db):
    diffs = [x - y for x, y in zip(da, db)]
    mean = sum(diffs) / len(diffs)
    rng = random.Random(SEED)
    boots = []
    for _ in range(RESAMPLES):
        s = 0.0
        for _ in range(len(diffs)):
            s += diffs[rng.randrange(len(diffs))]
        boots.append(s / len(diffs))
    boots.sort()
    lo = boots[int(0.025 * len(boots))]
    hi = boots[int(0.975 * len(boots)) - 1]
    return {"mean": mean, "ciLow": lo, "ciHigh": hi,
            "significant": bool(lo > 0 or hi < 0)}


def main():
    data = {}
    meta = {}
    for a in ARMS:
        d = json.load(open(os.path.join(HERE, "value_diag_race_%s.json" % a), encoding="utf-8"))
        data[a] = d["perCase"]["policy"]
        meta[a] = {"er": d["paths"]["policy"]["mean"],
                   "ciLow": d["paths"]["policy"]["ciLow"],
                   "ciHigh": d["paths"]["policy"]["ciHigh"],
                   "exactMatchRate": d["paths"]["policy"]["exactMatchRate"]}
    n = len(data["P4"])
    for a in ARMS:
        if len(data[a]) != n:
            raise SystemExit("%s: n uyusmuyor" % a)

    pairs = {}
    for a in ARMS:
        if a == "P4":
            continue
        pairs["P4_vs_%s" % a] = paired(data["P4"], data[a])

    payload = {"caseCount": n, "arms": meta, "pairs": pairs,
               "resamples": RESAMPLES, "seed": SEED}
    json.dump(payload, open(os.path.join(HERE, "race_analysis.json"), "w", encoding="utf-8"),
              indent=2, sort_keys=True)

    print("n = %d" % n)
    print("%-5s %9s %9s %9s %6s" % ("arm", "ER", "lo", "hi", "exact"))
    for a in sorted(ARMS, key=lambda x: meta[x]["er"]):
        v = meta[a]
        print("%-5s %9.6f %9.6f %9.6f %6.3f" % (a, v["er"], v["ciLow"], v["ciHigh"],
                                                v["exactMatchRate"]))
    print()
    print("%-10s %9s %9s %9s %s" % ("pair", "mean", "lo", "hi", "sig"))
    for k in sorted(pairs):
        v = pairs[k]
        print("%-10s %+0.6f %+0.6f %+0.6f %s" % (k, v["mean"], v["ciLow"], v["ciHigh"],
                                                 "*" if v["significant"] else ""))


if __name__ == "__main__":
    main()